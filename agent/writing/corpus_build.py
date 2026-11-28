"""Build the plagiarism corpus (`runtime/corpus/writing_samples.json`) from the manifest.

Pure logic with an injectable `fetch(url) -> str`; the CLI is `scripts/bootstrap_writing_corpus.py`.
Nothing is invented: a manifest source without a licence on the allow-list, a URL or text is
skipped and reported. The committed self-written model answers are always included."""

import json
import re
import unicodedata
from pathlib import Path

from agent.config import ROOT
from agent.writing.plagiarism import CORPUS_KEYS, load_corpus

MANIFEST = ROOT / "data" / "corpus" / "manifest.json"
MIN_WORDS = 50  # shorter texts are not essays
_WORD = re.compile(r"[A-Za-z0-9']+")


class CorpusBuildError(ValueError):
    pass


def normalise_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
    text = re.sub(r"[ \t ]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CorpusBuildError(f"Không đọc được {path}: {error}") from error


def load_self_written(path: Path) -> list[dict]:
    data = _read_json(path)
    docs = data["documents"] if isinstance(data, dict) else data
    return [{**d, "text": normalise_text(d["text"])} for d in docs]


def source_problem(source: dict, allowed: set[str]) -> str | None:
    """Why a manifest source cannot be used, or None."""
    for key in ("doc_id", "task_type", "license"):
        if not isinstance(source.get(key), str) or not source[key].strip():
            return f"thiếu {key}"
    if source["task_type"] not in {"task1", "task2"}:
        return "task_type phải là task1 hoặc task2"
    if source["license"] not in allowed:
        return f"giấy phép {source['license']!r} không nằm trong danh sách cho phép"
    url = source.get("url", "")
    if not isinstance(url, str) or not url.startswith(("http://", "https://")) \
            or "PLACEHOLDER" in url or "example.org" in url:
        return "thiếu URL thật"
    return None


def build_corpus(manifest_path: Path = MANIFEST, fetch=None, root: Path = ROOT):
    """Return (documents, report). `fetch(url)` downloads text; None skips every download."""
    manifest = _read_json(manifest_path)
    allowed = set(manifest.get("allowed_licenses", []))
    docs = load_self_written(root / manifest["self_written"])
    report = {"self_written": len(docs), "downloaded": 0, "skipped": []}
    seen = {d["doc_id"] for d in docs}
    for source in manifest.get("sources", []):
        label = source.get("doc_id", "?")
        problem = source_problem(source, allowed)
        if problem is None and source["doc_id"] in seen:
            problem = "doc_id bị trùng"
        if problem is None and fetch is None:
            problem = "bỏ qua tải về (chế độ offline)"
        if problem is None:
            try:
                text = normalise_text(fetch(source["url"]))
            except Exception as error:  # noqa: BLE001 - one bad source must not stop the build
                problem = f"tải lỗi: {type(error).__name__}"
        if problem is None and len(_WORD.findall(text)) < MIN_WORDS:
            problem = f"quá ngắn (< {MIN_WORDS} từ)"
        if problem:
            report["skipped"].append({"doc_id": label, "reason": problem})
            continue
        seen.add(source["doc_id"])
        docs.append({"doc_id": source["doc_id"], "task_type": source["task_type"],
                     "source_url": source["url"], "license": source["license"],
                     "author": source.get("attribution", ""), "text": text})
        report["downloaded"] += 1
    for doc in docs:
        missing = CORPUS_KEYS - doc.keys()
        if missing:
            raise CorpusBuildError(f"{doc.get('doc_id')}: thiếu {sorted(missing)}")
    report["total"] = len(docs)
    report["by_task"] = {t: sum(d["task_type"] == t for d in docs) for t in ("task1", "task2")}
    return docs, report


def write_corpus(docs: list[dict], output: Path) -> None:
    """Write then re-read through the production loader, so a bad file never stays behind."""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(docs, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        load_corpus(output)
    except ValueError:
        output.unlink(missing_ok=True)
        raise
