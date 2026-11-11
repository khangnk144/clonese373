"""Download official Writing descriptors to ignored runtime, chunk, embed and index them.

Run from repository root: uv run python scripts/bootstrap_writing_descriptors.py
No official PDF or extracted text is redistributed in the repository (runtime/ is ignored).
The index, JSON and PDF are only replaced after download, parsing and embedding all succeed.
"""

import hashlib
import json
import os
import shutil
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agent.writing.descriptor_parser import (
    SOURCE,
    TASK_PAGES,
    check_complete,
    parse_pdf,
)
from agent.writing.embedder import LocalEmbedder
from agent.writing.vector_store import VectorStore, descriptors_content_hash

MAX_PDF_BYTES = 20 * 1024 * 1024
MAX_REDIRECTS = 5


def download(url: str) -> bytes:
    """GET with size cap; redirects are followed manually and must stay on https."""
    for _ in range(MAX_REDIRECTS + 1):
        with httpx.stream("GET", url, timeout=60, follow_redirects=False) as response:
            if response.has_redirect_location:
                url = str(response.url.join(response.headers["location"]))
                if not url.startswith("https://"):
                    raise RuntimeError("Nguồn chuyển hướng sang địa chỉ không phải https.")
                continue
            response.raise_for_status()
            data = bytearray()
            for chunk in response.iter_bytes():
                data += chunk
                if len(data) > MAX_PDF_BYTES:
                    raise RuntimeError("PDF vượt quá giới hạn kích thước 20 MB.")
            return bytes(data)
    raise RuntimeError("Quá nhiều lần chuyển hướng.")


def main():
    directory = ROOT / "runtime" / "knowledge"
    directory.mkdir(parents=True, exist_ok=True)
    data = download(SOURCE)
    if not data.startswith(b"%PDF"):
        raise RuntimeError("Source did not return a PDF; ingestion stopped.")
    digest = hashlib.sha256(data).hexdigest()
    chunks = parse_pdf(data, digest)
    check_complete(chunks)
    embedder = LocalEmbedder()
    vectors = embedder.embed_passages([c["text"] for c in chunks])
    payload = {
        "source_url": SOURCE, "sha256": digest,
        "downloaded_at": datetime.now(UTC).isoformat(), "chunks": chunks,
    }
    json_bytes = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
    contents = {
        "writing_index.sqlite3": None,  # built below
        "writing_descriptors.json": json_bytes,
        "writing-descriptors.pdf": data,
    }
    staged = {name: directory / (name + ".tmp") for name in contents}
    backups = {name: directory / (name + ".bak") for name in contents}
    swapped = []
    try:
        for name, content in contents.items():
            if content is not None:
                staged[name].write_bytes(content)
        # Fresh index file, never mutated in place: a junk or locked old index cannot block it.
        staged["writing_index.sqlite3"].unlink(missing_ok=True)
        VectorStore(staged["writing_index.sqlite3"]).replace_all(
            chunks, vectors, embedder.name, embedder.dim, version=digest[:12],
            descriptors_sha256=descriptors_content_hash(payload),
        )
        # Index first, then JSON and PDF. A failure restores every file already swapped.
        for name in contents:
            target = directory / name
            if target.exists():
                shutil.copy2(target, backups[name])
            os.replace(staged[name], target)
            swapped.append(name)
    except BaseException:
        for name in reversed(swapped):
            target = directory / name
            if backups[name].exists():
                os.replace(backups[name], target)
            else:
                target.unlink(missing_ok=True)
        raise
    finally:
        for leftover in [*staged.values(), *backups.values()]:
            leftover.unlink(missing_ok=True)
    by_part = {p: sum(c["test_part"] == p for c in chunks) for p in TASK_PAGES}
    print(f"Indexed {len(chunks)} Writing chunks {by_part}; model={embedder.name} "
          f"dim={embedder.dim}; sha256={digest[:12]}.")


if __name__ == "__main__":
    try:
        main()
    except (httpx.HTTPError, RuntimeError, sqlite3.Error, OSError) as error:
        print(f"Setup failed: {error}", file=sys.stderr)
        raise SystemExit(1) from None
