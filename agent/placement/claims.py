"""Per-process claim: one placement operation per attempt (or per learner start) at a time.

A concurrent request is refused with 409 attempt_busy, never queued. Run a single uvicorn worker."""

import os
import threading
from contextlib import contextmanager
from pathlib import Path

from agent.placement.request_checks import PlacementError

_RUNNING: set[tuple[str, str]] = set()
_RUNNING_LOCK = threading.Lock()


@contextmanager
def claim(store_path: Path, key: str):
    # The resolved path makes two spellings of the same database share one claim.
    token = (os.path.normcase(str(Path(store_path).resolve())), key)
    with _RUNNING_LOCK:
        if token in _RUNNING:
            raise PlacementError(409, "attempt_busy")
        _RUNNING.add(token)
    try:
        yield
    finally:
        with _RUNNING_LOCK:
            _RUNNING.discard(token)
