import json
import os
import threading
import time
from pathlib import Path
from uuid import uuid4

from agent.config import ROOT

CASE_ID_ENV = "EVAL_CASE_ID"  # set by the eval runner around one case; never set in production
_SEQ: dict[str, int] = {}
_SEQ_LOCK = threading.Lock()


def _next_seq(path: Path) -> int:
    """Next 0-based line number of the trace file (caller holds _SEQ_LOCK); survives new Trace
    objects for the same run and a process restart."""
    key = str(path)
    if key not in _SEQ or not path.exists():
        _SEQ[key] = sum(1 for _ in path.open(encoding="utf-8")) if path.exists() else 0
    _SEQ[key] += 1
    return _SEQ[key] - 1


class Trace:
    """Metadata only: never store model prompts, candidate text, quotes or raw responses.

    `defaults` (version strings a service knows at run start) are added to every later line;
    values passed to `emit` win over them."""

    def __init__(self, directory: Path | None = None, callback=None, run_id: str | None = None):
        self.run_id = run_id or uuid4().hex
        self.directory = directory or ROOT / "runtime" / "traces"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / f"{self.run_id}.jsonl"
        self.callback = callback
        self.events = []
        self.defaults: dict = {}

    def emit(self, event: str, **metadata):
        case = {"case_id": os.environ[CASE_ID_ENV]} if os.environ.get(CASE_ID_ENV) else {}
        with _SEQ_LOCK:  # seq and the write are one step, so lines never land out of order
            row = {"run_id": self.run_id, "seq": _next_seq(self.path), "timestamp": time.time(),
                   "event": event, **self.defaults, **case, **metadata}
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.events.append(row)
        if self.callback:
            self.callback(row)
