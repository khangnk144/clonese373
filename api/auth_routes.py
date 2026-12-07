"""Sign-up, login, logout and "who am I". Credential checks live in agent.auth.AuthStore."""

import time
from collections import defaultdict

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from agent.auth.registration import RegistrationError, UsernameTaken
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


REGISTER_LIMIT = 5
REGISTER_WINDOW_SECONDS = 600
REGISTER_THROTTLED = "Đăng ký quá nhiều lần, vui lòng thử lại sau."


class RegisterBody(BaseModel):
    """Plain strings: the rules and their Vietnamese messages live in agent.auth.registration.
    Unknown fields (role, class_id...) are ignored."""

    username: str = Field(max_length=200)
    display_name: str = Field(max_length=500)
    password: str = Field(max_length=1000)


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
    signups: dict[str, list[float]] = defaultdict(list)  # client ip -> successful sign-up times

    @router.post("/register", status_code=201)
    def register(body: RegisterBody, request: Request):
        if not auth_on(request):
            return JSONResponse({"detail": "Đăng ký đang tắt (AUTH_REQUIRED=0)."}, status_code=400)
        auth = request.app.state.auth
        ip = request.client.host if request.client else "unknown"
        now = time.time()
        recent = [t for t in signups[ip] if now - t < REGISTER_WINDOW_SECONDS]
        signups[ip] = recent
        if len(recent) >= REGISTER_LIMIT:
            return JSONResponse({"detail": REGISTER_THROTTLED}, status_code=429,
                                headers={"Retry-After": str(int(REGISTER_WINDOW_SECONDS - (now - recent[0])) + 1)})
        try:
            user = auth.register_learner(body.username, body.display_name, body.password)
        except UsernameTaken as exc:
            return JSONResponse({"detail": str(exc), "field": exc.field}, status_code=409)
        except RegistrationError as exc:
            return JSONResponse({"detail": str(exc), "field": exc.field}, status_code=422)
        signups[ip].append(now)
        auth.revoke_session(request.cookies.get(COOKIE_NAME))
        principal = auth.principal_for(user)
        response = JSONResponse(me_view(request, principal), status_code=201)
        set_session_cookie(response, auth.create_session(user.user_id))
        audit(request, principal, "register", target_learner_id=user.user_id,
              new_value={"class_id": user.class_id})
        return response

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

