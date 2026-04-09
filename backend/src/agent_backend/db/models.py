from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, JSON, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from agent_backend.db.base import Base, TimestampMixin
from agent_backend.utils.datetime import utcnow

BigIntType = BigInteger().with_variant(Integer, "sqlite")


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    user_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    username: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    nickname: Mapped[str | None] = mapped_column(String(100), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[int] = mapped_column(SmallInteger, default=1)

    sessions: Mapped[list["ChatSession"]] = relationship(back_populates="user")
    executions: Mapped[list["Execution"]] = relationship(back_populates="user")
    messages: Mapped[list["Message"]] = relationship(back_populates="user")


class ChatSession(TimestampMixin, Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    session_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), default="新会话")
    status: Mapped[str] = mapped_column(String(32), default="idle")
    last_message_preview: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, default=0)

    user: Mapped["User"] = relationship(back_populates="sessions")
    messages: Mapped[list["Message"]] = relationship(back_populates="session")
    executions: Mapped[list["Execution"]] = relationship(back_populates="session")


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    message_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    execution_id: Mapped[int | None] = mapped_column(
        ForeignKey("executions.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(32))
    message_type: Mapped[str] = mapped_column(String(32), default="normal")
    name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    tool_calls: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    tool_call_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content_format: Mapped[str] = mapped_column(String(32), default="markdown")
    token_count: Mapped[int] = mapped_column(Integer, default=0)
    seq_no: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow)

    session: Mapped["ChatSession"] = relationship(back_populates="messages")
    user: Mapped["User"] = relationship(back_populates="messages")
    execution: Mapped["Execution | None"] = relationship(
        back_populates="messages",
        foreign_keys=[execution_id],
    )


class Execution(TimestampMixin, Base):
    __tablename__ = "executions"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    response_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("sessions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    message_id: Mapped[int] = mapped_column(
        ForeignKey("messages.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    trace_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    model: Mapped[str] = mapped_column(String(128))
    stream: Mapped[bool] = mapped_column(Boolean, default=True)
    execution_status: Mapped[str] = mapped_column(String(32), default="running")
    finish_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    total_tokens: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    user: Mapped["User"] = relationship(back_populates="executions")
    session: Mapped["ChatSession"] = relationship(back_populates="executions")
    message: Mapped["Message"] = relationship(foreign_keys=[message_id])
    messages: Mapped[list["Message"]] = relationship(
        back_populates="execution",
        foreign_keys="Message.execution_id",
    )
    events: Mapped[list["ExecutionEvent"]] = relationship(back_populates="execution")
    nodes: Mapped[list["ExecutionNode"]] = relationship(back_populates="execution")
    tool_calls: Mapped[list["ToolCall"]] = relationship(back_populates="execution")
    subagents: Mapped[list["SubagentRecord"]] = relationship(back_populates="execution")
    thought_summaries: Mapped[list["ThoughtSummary"]] = relationship(back_populates="execution")


class ExecutionNode(TimestampMixin, Base):
    __tablename__ = "execution_nodes"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    node_name: Mapped[str] = mapped_column(String(128))
    node_type: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default="pending")
    summary: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    input_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    output_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    execution: Mapped["Execution"] = relationship(back_populates="nodes")
    tools: Mapped[list["ToolCall"]] = relationship(back_populates="node")
    subagents: Mapped[list["SubagentRecord"]] = relationship(back_populates="node")


class ToolCall(TimestampMixin, Base):
    __tablename__ = "tool_calls"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    node_id: Mapped[int | None] = mapped_column(
        ForeignKey("execution_nodes.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    tool_name: Mapped[str] = mapped_column(String(128))
    tool_args: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    raw_result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    result_summary: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="running")
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    execution: Mapped["Execution"] = relationship(back_populates="tool_calls")
    node: Mapped["ExecutionNode | None"] = relationship(back_populates="tools")


class SubagentRecord(TimestampMixin, Base):
    __tablename__ = "subagent_records"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    node_id: Mapped[int | None] = mapped_column(
        ForeignKey("execution_nodes.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    agent_name: Mapped[str] = mapped_column(String(128))
    role_desc: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="running")
    input_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    output_summary: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    output_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=False), nullable=True)

    execution: Mapped["Execution"] = relationship(back_populates="subagents")
    node: Mapped["ExecutionNode | None"] = relationship(back_populates="subagents")


class ThoughtSummary(Base):
    __tablename__ = "thought_summaries"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    stage: Mapped[str] = mapped_column(String(64))
    summary: Mapped[str] = mapped_column(String(2000))
    seq_no: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow)

    execution: Mapped["Execution"] = relationship(back_populates="thought_summaries")


class ExecutionEvent(Base):
    __tablename__ = "execution_events"

    id: Mapped[int] = mapped_column(BigIntType, primary_key=True, autoincrement=True)
    execution_id: Mapped[int] = mapped_column(
        ForeignKey("executions.id", ondelete="RESTRICT", onupdate="CASCADE"),
        index=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    event_payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    seq_no: Mapped[int] = mapped_column(Integer, default=0, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), default=utcnow)

    execution: Mapped["Execution"] = relationship(back_populates="events")
