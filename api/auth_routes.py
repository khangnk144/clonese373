"""Login, logout and "who am I". Credential checks live in agent.auth.AuthStore."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.auth.store import BAD_CREDENTIALS, InvalidCredentials, LoginLocked
from api.auth import (
    COOKIE_NAME,
    LOCAL,
    audit,
    auth_on,
    clear_session_cookie,
    current_principal,
    set_session_cookie,
)


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


def me_view(request: Request, principal) -> dict:
    """Public profile of the caller (never the password hash or the token)."""
    if not auth_on(request):
        return {"user_id": LOCAL.user_id, "username": "local", "display_name": LOCAL.display_name,
                "role": LOCAL.role, "class_ids": [], "classes": [], "auth_required": False}
    auth = request.app.state.auth
    user = auth.get_user(principal.user_id)
    classes = auth.classes_of(user) if user else []
    return {"user_id": principal.user_id, "username": user.username if user else "",
            "display_name": principal.display_name, "role": principal.role,
            "class_ids": principal.class_ids,
            "classes": [{"class_id": c.class_id, "name": c.name} for c in classes],
            "auth_required": True}


def build_router() -> APIRouter:
    router = APIRouter(prefix="/api/auth")

    @router.post("/login")
    def login(body: LoginBody, request: Request):
        if not auth_on(request):
            return JSONResponse({"detail": "Đăng nhập đang tắt (AUTH_REQUIRED=0)."},
                                status_code=400)
        auth = request.app.state.auth
        name = body.username.strip()[:64]
        try:
            user = auth.authenticate(body.username, body.password)
        except LoginLocked as exc:
            audit(request, None, "login_failed", actor_id=name, outcome="denied", reason="locked")
            return JSONResponse({"detail": str(exc)}, status_code=429,
                                headers={"Retry-After": str(exc.retry_after)})
        except InvalidCredentials:
            audit(request, None, "login_failed", actor_id=name, outcome="denied",
                  reason="bad_credentials")
            return JSONResponse({"detail": BAD_CREDENTIALS}, status_code=401)
        auth.revoke_session(request.cookies.get(COOKIE_NAME))  # never keep an older session alive
        principal = auth.principal_for(user)
        response = JSONResponse(me_view(request, principal))
        set_session_cookie(response, auth.create_session(user.user_id))
        audit(request, principal, "login")
        return response

    @router.post("/logout")
    def logout(request: Request):
        response = JSONResponse({"ok": True})
        if auth_on(request):
            auth = request.app.state.auth
            token = request.cookies.get(COOKIE_NAME)
            principal = auth.principal_for_token(token)
            if auth.revoke_session(token) and principal:
                audit(request, principal, "logout")
            clear_session_cookie(response)
        return response

    @router.get("/me")
    def me(request: Request):
        principal = current_principal(request)
        return me_view(request, principal)

    return router

