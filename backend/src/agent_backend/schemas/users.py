from __future__ import annotations

from pydantic import BaseModel, EmailStr

from agent_backend.schemas.common import TimestampedModel


class UserCreate(BaseModel):
    user_uid: str
    username: str
    nickname: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    avatar_url: str | None = None


class UserUpdate(BaseModel):
    username: str | None = None
    nickname: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    avatar_url: str | None = None
    status: int | None = None


class UserRead(TimestampedModel):
    id: int
    user_uid: str
    username: str
    nickname: str | None
    email: EmailStr | None
    phone: str | None
    avatar_url: str | None
    status: int
