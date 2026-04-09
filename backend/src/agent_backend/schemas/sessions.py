from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from agent_backend.schemas.common import ORMModel, TimestampedModel


class SessionCreate(BaseModel):
    user_uid: str
    title: str


class SessionUpdate(BaseModel):
    title: str | None = None
    status: str | None = None
    thread_id: str | None = None


class SessionRead(TimestampedModel):
    session_uid: str
    title: str
    status: str
    thread_id: str | None = None


class MessageRead(ORMModel):
    message_uid: str
    role: str
    content: str
    message_type: str
    created_at: datetime
