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


class SessionRead(TimestampedModel):
    session_uid: str
    title: str
    status: str
    last_message_preview: str | None = None


class MessageRead(ORMModel):
    message_uid: str
    role: str
    content: str | None
    message_type: str
    name: str | None = None
    content_format: str
    token_count: int
    seq_no: int
    created_at: datetime
