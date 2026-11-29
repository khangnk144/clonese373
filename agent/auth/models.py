"""Pydantic models for accounts and the authenticated caller."""

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["learner", "teacher"]
OWNER_KINDS = ("speaking_session", "writing_attempt", "mock_exam", "placement_attempt", "panel_run")


class User(BaseModel):
    user_id: str
    username: str
    display_name: str
    role: Role
    class_id: str | None = None
    consent_code: str | None = None
    allow_teacher_audio: bool = False
    simulated: bool = True


class ClassInfo(BaseModel):
    class_id: str
    name: str
    teacher_id: str | None = None


class Principal(BaseModel):
    """Who is calling: built from a login session, never from request input."""

    user_id: str
    role: Role
    display_name: str
    class_ids: list[str] = Field(default_factory=list)
