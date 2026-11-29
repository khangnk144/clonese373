"""Tạo kho đạo văn UC-02: runtime/corpus/writing_samples.json.

Gộp bộ bài mẫu tự viết (data/corpus/self_written_samples.json, luôn có) với các nguồn công khai
trong data/corpus/manifest.json (nếu nhóm đã điền; cần mạng). Không chạy được thì kho cũ giữ nguyên.

  python scripts/bootstrap_writing_corpus.py            # tải nguồn trong manifest, ghi kho
  python scripts/bootstrap_writing_corpus.py --offline  # chỉ bộ tự viết
  python scripts/bootstrap_writing_corpus.py --dry-run  # chỉ in báo cáo
"""

import argparse
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.writing.corpus_build import MANIFEST, build_corpus, write_corpus  # noqa: E402
from agent.writing.plagiarism import CORPUS_PATH  # noqa: E402

MAX_BYTES = 2_000_000


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "ielts-agent-corpus-bootstrap"})
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310 - https/http only
        return response.read(MAX_BYTES).decode("utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--output", type=Path, default=CORPUS_PATH)
    parser.add_argument("--offline", action="store_true", help="không tải nguồn nào")
    parser.add_argument("--dry-run", action="store_true", help="không ghi tệp")
    options = parser.parse_args()
    docs, report = build_corpus(options.manifest, None if options.offline else fetch)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if options.dry_run:
        return 0
    write_corpus(docs, options.output)
    print(f"Đã ghi {len(docs)} bài vào {options.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
