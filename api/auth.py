"""Authentication plumbing for the HTTP layer: session cookie, principal, role and ownership.

When auth is disabled (`app.state.auth_required` False: tests, AUTH_REQUIRED=0) every request is
the built-in local learner and ownership checks pass, so pre-login behaviour is unchanged."""

import logging
import os
import re
import secrets

from fastapi import Depends, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from agent.auth.models import Principal
from agent.placement.bank import AUDIO_ROUTE

log = logging.getLogger("uvicorn.error")

COOKIE_NAME = "ielts_session"
PLACEMENT_GUEST_COOKIE = "ielts_placement_guest"
GUEST_PATTERN = re.compile(r"^guest_[0-9a-f]{24}$")
PLACEMENT_GUEST_ATTEMPT_PATH = re.compile(
    r"^/api/placement/attempts/[^/]+(?:/(?:answer|cancel|sections/(?:reading|listening|writing|speaking)/submit))?$"
)
SESSION_MAX_AGE = 12 * 3600
LOGIN_REQUIRED = "Vui lòng đăng nhập."
TEACHER_NO_PRACTICE = "Tài khoản giáo viên không làm bài luyện tập."
OPEN_PATHS = frozenset({"/api/health", "/api/auth/login", "/api/auth/logout",
                       "/api/auth/register"})
LOCAL = Principal(user_id="local", role="learner", display_name="Local demo", class_ids=[])
LEARNER_PATTERN = r"^[A-Za-z0-9_-]{1,40}$"


def env_auth_required() -> bool:
    return os.getenv("AUTH_REQUIRED", "1").strip().lower() not in ("0", "false", "no", "off")


def auth_on(request: Request) -> bool:
    return bool(getattr(request.app.state, "auth_required", False))


def cookie_options() -> dict:
    return {"httponly": True, "samesite": "strict", "path": "/",
            "secure": os.getenv("COOKIE_SECURE") == "1"}


def set_session_cookie(response, token: str) -> None:
    response.set_cookie(COOKIE_NAME, token, max_age=SESSION_MAX_AGE, **cookie_options())


def clear_session_cookie(response) -> None:
    response.delete_cookie(COOKIE_NAME, **cookie_options())


def placement_guest_id(request: Request) -> str | None:
    raw = request.cookies.get(PLACEMENT_GUEST_COOKIE)
    return raw if raw and GUEST_PATTERN.fullmatch(raw) else None


def new_placement_guest_id() -> str:
    return f"guest_{secrets.token_hex(12)}"


def set_placement_guest_cookie(response, guest_id: str) -> None:
    response.set_cookie(PLACEMENT_GUEST_COOKIE, guest_id, max_age=7 * 86400, **cookie_options())


def clear_placement_guest_cookie(response) -> None:
    response.delete_cookie(PLACEMENT_GUEST_COOKIE, **cookie_options())


def _resolve(request: Request) -> Principal | None:
    if hasattr(request.state, "principal"):
        return request.state.principal
    principal = request.app.state.auth.principal_for_token(request.cookies.get(COOKIE_NAME))
    request.state.principal = principal
    return principal


def is_open_path(request: Request) -> bool:
    path = request.url.path
    if path in OPEN_PATHS:
        return True
    if request.method in ("GET", "HEAD") and path in ("/api/bank", "/api/writing/bank", "/api/mock/papers"):
        return True
    if path == "/api/placement/attempts" and request.method == "POST":
        return True
    if placement_guest_id(request) is not None and PLACEMENT_GUEST_ATTEMPT_PATH.fullmatch(path):
        return True
    return path.startswith(AUDIO_ROUTE) and request.method in ("GET", "HEAD")


def gate(request: Request) -> None:
    """App-level dependency: every /api route needs a login except the open ones."""
    if auth_on(request) and not is_open_path(request) and _resolve(request) is None:
        raise HTTPException(status_code=401, detail=LOGIN_REQUIRED)


def current_principal(request: Request) -> Principal:
    if not auth_on(request):
        return LOCAL
    principal = _resolve(request)
    if principal is None:
        raise HTTPException(status_code=401, detail=LOGIN_REQUIRED)
    return principal


def learner_principal(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.role != "learner":
        raise HTTPException(status_code=403, detail=TEACHER_NO_PRACTICE)
    return principal


def teacher_principal(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.role != "teacher":
        raise HTTPException(status_code=403, detail="Chức năng này chỉ dành cho giáo viên.")
    return principal


# ---- audit ---------------------------------------------------------------------------
def audit(request: Request, principal: Principal | None, action: str, **fields) -> None:
    """Best effort: a failing audit write is logged, never turned into a user-facing error.
    Skipped when auth is off (no accounts to account for)."""
    if not auth_on(request):
        return
    actor_id = principal.user_id if principal else fields.pop("actor_id", None)
    try:
        request.app.state.audit.record(
            actor_id=actor_id, actor_role=principal.role if principal else None,
            action=action, **fields)
    except Exception:  # noqa: BLE001 - audit must not break the request
        log.exception("audit write failed")


# ---- ownership -----------------------------------------------------------------------
def register_owner(request: Request, kind: str, resource_id: str, principal: Principal) -> None:
    if auth_on(request):
        request.app.state.auth.set_owner(kind, resource_id, principal.user_id)


def forget_owner(request: Request, kind: str, resource_id: str) -> None:
    if auth_on(request):
        request.app.state.auth.delete_owner(kind, resource_id)


def owns(request: Request, kind: str, resource_id: str, principal: Principal) -> bool:
    if not auth_on(request):
        return True
    return request.app.state.auth.owner_of(kind, resource_id) == principal.user_id


def owned_ids(request: Request, kind: str, principal: Principal) -> set[str] | None:
    """Ids the principal owns, or None when ownership is not enforced."""
    if not auth_on(request):
        return None
    return set(request.app.state.auth.owned_ids(kind, principal.user_id))


def audit_denied(request: Request, principal: Principal, kind: str, resource_id: str,
                 reason: str = "not_owner") -> None:
    owner = request.app.state.auth.owner_of(kind, resource_id) if auth_on(request) else None
    audit(request, principal, "access_denied", target_learner_id=owner, resource_kind=kind,
          resource_id=resource_id, outcome="denied", reason=reason)


def check_owner(request: Request, kind: str, resource_id: str, principal: Principal) -> bool:
    """True when allowed; otherwise audits `access_denied` and returns False (caller answers
    404 so the resource's existence is not revealed)."""
    if owns(request, kind, resource_id, principal):
        return True
    audit_denied(request, principal, kind, resource_id)
    return False


def scoped_learner(request: Request, principal: Principal = Depends(learner_principal),
                   learner_id: str | None = Query(None, pattern=LEARNER_PATTERN)) -> str:
    """The learner id for SRS/placement routes. No-auth: the old `?learner_id=` (default
    "local"). Auth: always the caller; a different explicit value is refused and audited."""
    if not auth_on(request):
        return learner_id or "local"
    if learner_id is not None and learner_id != principal.user_id:
        audit(request, principal, "access_denied", target_learner_id=learner_id,
              resource_kind="learner_scope", resource_id=learner_id, outcome="denied",
              reason="learner_id_mismatch")
        raise HTTPException(status_code=403, detail="Bạn chỉ được truy cập dữ liệu của chính mình.")
    return principal.user_id


def not_found(detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=404)
