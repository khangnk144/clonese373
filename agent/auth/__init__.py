"""Login, roles and data ownership (stdlib + pydantic only)."""

from agent.auth.models import ClassInfo, Principal, User
from agent.auth.policy import (
    PermissionDenied,
    can_view_learner,
    require_learner,
    require_teacher,
    require_view_learner,
)
from agent.auth.store import AuthStore, InvalidCredentials, LoginLocked

__all__ = [
    "AuthStore", "ClassInfo", "InvalidCredentials", "LoginLocked", "PermissionDenied",
    "Principal", "User", "can_view_learner", "require_learner", "require_teacher",
    "require_view_learner",
]
