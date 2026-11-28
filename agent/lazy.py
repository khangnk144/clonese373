"""Defer building an object (usually one that opens a SQLite file) until first use."""

import threading


class Lazy:
    """Transparent proxy: `Lazy(AuthStore).get_user(...)` builds the target on first access."""

    def __init__(self, factory):
        object.__setattr__(self, "_factory", factory)
        object.__setattr__(self, "_target", None)
        object.__setattr__(self, "_lock", threading.Lock())

    def _resolve(self):
        target = object.__getattribute__(self, "_target")
        if target is None:
            with object.__getattribute__(self, "_lock"):
                target = object.__getattribute__(self, "_target")
                if target is None:
                    target = object.__getattribute__(self, "_factory")()
                    object.__setattr__(self, "_target", target)
        return target

    def __getattr__(self, name):
        return getattr(self._resolve(), name)
