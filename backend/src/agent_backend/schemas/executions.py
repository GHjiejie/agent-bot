from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict

from agent_backend.schemas.common import ORMModel


class ExecutionRead(ORMModel):
    execution_uid: str
    response_id: str
    session_uid: str
    user_uid: str
    model: str
    execution_status: str
    started_at: datetime
    ended_at: datetime | None = None


class ExecutionEventRead(ORMModel):
    event_uid: str
    sequence: int
    event_type: str
    event_status: str | None = None
    summary: str | None = None
    payload: dict[str, Any] | None = None
    created_at: datetime


class ExecutionNodeRead(ORMModel):
    node_uid: str
    node_name: str
    status: str
    summary: str | None = None
    started_at: datetime
    ended_at: datetime | None = None


class ToolCallRead(ORMModel):
    tool_call_uid: str
    tool_name: str
    arguments: dict[str, Any] | None = None
    status: str
    result_summary: str | None = None
    error_message: str | None = None
    started_at: datetime
    ended_at: datetime | None = None


class SubagentRead(ORMModel):
    subagent_uid: str
    agent_name: str
    responsibility: str
    status: str
    result_summary: str | None = None
    duration_ms: int
    started_at: datetime
    ended_at: datetime | None = None


class StopExecutionRequest(BaseModel):
    execution_uid: str
