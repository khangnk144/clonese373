"""Project-owned SQLite vector store: float32 BLOBs, metadata filter, brute-force cosine."""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

import numpy as np

REBUILD_HINT = "Chạy lại `uv run python scripts/bootstrap_writing_descriptors.py` để dựng lại chỉ mục."
MAX_SEARCH_K = 10
COLUMNS = ("chunk_id", "test_part", "criterion", "band", "version", "source_url", "page", "text")
SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS chunks (
  chunk_id TEXT PRIMARY KEY, test_part TEXT NOT NULL, criterion TEXT NOT NULL,
  band INTEGER NOT NULL, version TEXT NOT NULL, source_url TEXT NOT NULL,
  page INTEGER, text TEXT NOT NULL, vector BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_filter ON chunks (test_part, criterion, band);
"""


def descriptors_content_hash(payload: dict) -> str:
    """Hash of the descriptor content only (downloaded_at excluded): same content, same hash."""
    content = {k: v for k, v in payload.items() if k != "downloaded_at"}
    canonical = json.dumps(content, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@contextmanager
def _corruption_guard():
    """Reads of a missing/empty/junk index file surface as one actionable error."""
    try:
        yield
    except sqlite3.Error as error:
        raise RuntimeError(
            f"Chỉ mục descriptor Writing không đọc được ({error}). {REBUILD_HINT}"
        ) from error


class VectorStore:
    def __init__(self, path: Path, descriptors_path: Path | None = None):
        self.path = Path(path)
        # Sibling descriptors JSON written by the bootstrap; checked against the index when present.
        self.descriptors_path = (Path(descriptors_path) if descriptors_path
                                 else self.path.with_name("writing_descriptors.json"))
        self._verified = None  # (mtime_ns, size, recorded hash) of the last JSON that matched

    def _connect(self, *, create=False):
        if not create and not self.path.exists():
            raise RuntimeError(f"Chưa có chỉ mục descriptor Writing. {REBUILD_HINT}")
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        return closing(sqlite3.connect(self.path))

    def replace_all(self, chunks, vectors, embed_model: str, dim: int, version: str = "",
                    descriptors_sha256: str = ""):
        """Replace the whole index in one transaction: readers never see a partial index."""
        vectors = np.asarray(vectors, dtype=np.float32)
        if vectors.shape != (len(chunks), dim):
            raise ValueError("Số vector hoặc số chiều không khớp với chunks.")
        rows = [
            (*(c[k] for k in COLUMNS), vectors[i].tobytes()) for i, c in enumerate(chunks)
        ]
        with self._connect(create=True) as db, db:
            db.executescript(SCHEMA)
            db.execute("DELETE FROM chunks")
            db.execute("DELETE FROM meta")
            db.executemany(f"INSERT INTO chunks VALUES ({','.join('?' * 9)})", rows)
            db.executemany(
                "INSERT INTO meta VALUES (?, ?)",
                [("embed_model", embed_model), ("dim", str(dim)), ("version", version),
                 ("descriptors_sha256", descriptors_sha256)],
            )

    def info(self) -> dict:
        with _corruption_guard(), self._connect() as db:
            meta = dict(db.execute("SELECT key, value FROM meta"))
            count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        if "embed_model" not in meta:
            raise RuntimeError(f"Chỉ mục descriptor Writing bị hỏng. {REBUILD_HINT}")
        return {"count": count, "embed_model": meta["embed_model"],
                "dim": int(meta["dim"]), "version": meta.get("version", ""),
                "descriptors_sha256": meta.get("descriptors_sha256", "")}

    def ensure_compatible(self, embed_model: str, dim: int) -> dict:
        info = self.info()
        if (info["embed_model"], info["dim"]) != (embed_model, dim):
            raise RuntimeError(
                f"Chỉ mục được dựng bằng {info['embed_model']} ({info['dim']} chiều), "
                f"nhưng embedder hiện tại là {embed_model} ({dim} chiều). {REBUILD_HINT}"
            )
        recorded = info["descriptors_sha256"]
        if recorded and self.descriptors_path.exists():
            stat = self.descriptors_path.stat()
            key = (stat.st_mtime_ns, stat.st_size, recorded)
            if key != self._verified:
                try:
                    payload = json.loads(self.descriptors_path.read_text(encoding="utf-8"))
                    actual = descriptors_content_hash(payload)
                except (OSError, ValueError, AttributeError):
                    actual = ""
                if actual != recorded:
                    raise RuntimeError(
                        f"Chỉ mục và {self.descriptors_path.name} thuộc hai phiên bản khác nhau "
                        f"hoặc tệp bị hỏng. {REBUILD_HINT}"
                    )
                self._verified = key
        return info

    def _row(self, row, score=None) -> dict:
        chunk = dict(zip(COLUMNS, row, strict=False))
        if score is not None:
            chunk["score"] = score
        return chunk

    def get(self, chunk_id: str) -> dict | None:
        with _corruption_guard(), self._connect() as db:
            row = db.execute(
                f"SELECT {','.join(COLUMNS)} FROM chunks WHERE chunk_id = ?", (chunk_id,)
            ).fetchone()
        return self._row(row) if row else None

    def search(self, query_vec, *, test_part, criterion, band=None, band_window=1, k=3):
        """Filter by metadata first, then rank only the surviving chunks by cosine."""
        if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= MAX_SEARCH_K:
            raise ValueError(f"k phải nằm trong 1-{MAX_SEARCH_K}.")
        sql = f"SELECT {','.join(COLUMNS)}, vector FROM chunks WHERE test_part = ? AND criterion = ?"
        params = [test_part, criterion]
        if band is not None:
            sql += " AND band BETWEEN ? AND ?"
            params += [band - band_window, band + band_window]
        with _corruption_guard(), self._connect() as db:
            rows = db.execute(sql, params).fetchall()
        if not rows:
            return []
        query = np.asarray(query_vec, dtype=np.float32)
        matrix = np.vstack([np.frombuffer(r[-1], dtype=np.float32) for r in rows])
        if matrix.shape[1] != query.shape[0]:
            raise RuntimeError(f"Vector truy vấn sai số chiều so với chỉ mục. {REBUILD_HINT}")
        scores = matrix @ query
        order = np.argsort(-scores, kind="stable")[:k]
        return [self._row(rows[i][:-1], float(scores[i])) for i in order]
