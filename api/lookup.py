"""Session-key resolution and trace file reading for the HTTP layer."""

import json
import re

from agent.config import ROOT

HEX32 = re.compile(r"[0-9a-f]{32}")
MIN_PREFIX = 4


class NotFound(LookupError):
    pass


class Ambiguous(LookupError):
    pass


class Busy(LookupError):
    pass


def resolve_session_id(store, key, *, full_only=False):
    """Full id, or (unless full_only) a case-insensitive prefix such as 'SP-26EB' / '26eb'."""
    ids = store.session_ids()
    if key in ids:
        return key
    if full_only:
        raise NotFound("Cần session_id đầy đủ để thực hiện thao tác này.")
    wanted = key.strip().lower().removeprefix("sp-")
    # Very short prefixes would match arbitrary sessions.
    matches = [i for i in ids if len(wanted) >= MIN_PREFIX and i.lower().startswith(wanted)]
    if not matches:
        raise NotFound("Không tìm thấy phiên local này.")
    if len(matches) > 1:
        raise Ambiguous("Mã phiên khớp nhiều phiên; nhập thêm ký tự hoặc dùng session_id đầy đủ.")
    return matches[0]


def read_trace(session, trace_dir=None):
    directory = trace_dir or ROOT / "runtime" / "traces"
    rows = []
    for run_id in session.run_ids:
        # run_ids come from stored (possibly imported) JSON: never let them build a path.
        path = directory / f"{run_id}.jsonl"
        if HEX32.fullmatch(run_id) and path.exists():
            rows.extend(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                        if line.strip())
    return sorted(rows, key=lambda row: row["timestamp"])
