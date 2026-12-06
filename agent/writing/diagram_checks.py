"""Small validators shared by the process and map checks (stdlib only)."""

import re
from numbers import Real

DIAGRAM_TYPES = {"process_diagram": "process", "map": "map"}
ID_PATTERN = re.compile(r"[a-z0-9][a-z0-9_-]*")


def text(value, limit=80):
    return isinstance(value, str) and bool(value.strip()) and len(value) <= limit


def num(value):
    return isinstance(value, Real) and not isinstance(value, bool)


def ident(value, what):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise ValueError(f"{what} id must be lowercase letters, digits, - or _.")
    return value


def keys(obj, required, optional, what):
    if not isinstance(obj, dict) or not required <= obj.keys() or obj.keys() - required - optional:
        raise ValueError(f"Invalid {what} structure.")
