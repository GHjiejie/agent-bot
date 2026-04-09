from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agent_backend.db.base import Base, TimestampMixin
from agent_backend.utils.datetime import utcnow


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(64))
    nickname: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[int] = mapped_column(Integer, default=1)

    sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user")
    executions: Mapped[list["Execution"]] = relationship(back_populates="user")


class ChatSession(TimestampMixin, Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32), default="idle")
    thread_id: Mapped[str | None] = mapped_column(String(128), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sessions")
    messages: Mapped[list["Message"]] = relationship(back_populates="session")
    executions: Mapped[list["Execution"]] = relationship(back_populates="session")


class Execution(TimestampMixin, Base):
    __tablename__ = "executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    response_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    model: Mapped[str] = mapped_column(String(128))
    stream: Mapped[bool] = mapped_column(Boolean, default=False)
    execution_status: Mapped[str] = mapped_column(String(32), default="running")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )
    request_metadata: Mapped[dict[str, Any] | None] = mapped_column(
        JSON, nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship(back_populates="executions")
    session: Mapped["ChatSession"] = relationship(back_populates="executions")
    messages: Mapped[list["Message"]] = relationship(back_populates="execution")
    events: Mapped[list["ExecutionEvent"]] = relationship(back_populates="execution")
    nodes: Mapped[list["ExecutionNode"]] = relationship(back_populates="execution")
    tool_calls: Mapped[list["ToolCall"]] = relationship(back_populates="execution")
    subagents: Mapped[list["SubagentRecord"]] = relationship(back_populates="execution")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id"), index=True)
    execution_id: Mapped[int | None] = mapped_column(
        ForeignKey("executions.id"), nullable=True, index=True
    )
    role: Mapped[str] = mapped_column(String(32))
    content: Mapped[str] = mapped_column(Text)
    message_type: Mapped[str] = mapped_column(String(32), default="normal")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )

    session: Mapped["ChatSession"] = relationship(back_populates="messages")
    execution: Mapped["Execution | None"] = relationship(back_populates="messages")


class ExecutionEvent(Base):
    __tablename__ = "execution_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("executions.id"), index=True)
    sequence: Mapped[int] = mapped_column(Integer, index=True)
    event_type: Mapped[str] = mapped_column(String(64))
    event_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )

    execution: Mapped["Execution"] = relationship(back_populates="events")


class ExecutionNode(Base):
    __tablename__ = "execution_nodes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    node_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("executions.id"), index=True)
    node_name: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )

    execution: Mapped["Execution"] = relationship(back_populates="nodes")


class ToolCall(Base):
    __tablename__ = "tool_calls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tool_call_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("executions.id"), index=True)
    tool_name: Mapped[str] = mapped_column(String(128))
    arguments: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(32))
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )

    execution: Mapped["Execution"] = relationship(back_populates="tool_calls")


class SubagentRecord(Base):
    __tablename__ = "subagent_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subagent_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    execution_id: Mapped[int] = mapped_column(ForeignKey("executions.id"), index=True)
    agent_name: Mapped[str] = mapped_column(String(128))
    responsibility: Mapped[str] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(32))
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), default=utcnow
    )
    ended_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=False), nullable=True
    )

    execution: Mapped["Execution"] = relationship(back_populates="subagents")
