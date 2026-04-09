from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from agent_backend.schemas.common import ORMModel


class ExecutionRead(ORMModel):
    execution_uid: str
    response_id: str
    session_uid: str
    user_uid: str
    trace_id: str
    model: str
    execution_status: str
    finish_reason: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime
    ended_at: datetime | None = None


class ExecutionEventRead(ORMModel):
    id: int
    event_type: str
    event_payload: dict[str, Any]
    seq_no: int
    created_at: datetime


class ExecutionNodeRead(ORMModel):
    id: int
    node_name: str
    node_type: str
    status: str
    summary: str | None = None
    input_payload: dict[str, Any] | None = None
    output_payload: dict[str, Any] | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class ToolCallRead(ORMModel):
    id: int
    node_id: int | None = None
    tool_name: str
    tool_args: dict[str, Any] | None = None
    raw_result: dict[str, Any] | None = None
    status: str
    result_summary: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class SubagentRead(ORMModel):
    id: int
    node_id: int | None = None
    agent_name: str
    role_desc: str | None = None
    status: str
    input_payload: dict[str, Any] | None = None
    output_summary: str | None = None
    output_payload: dict[str, Any] | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class StopExecutionRequest(BaseModel):
    execution_uid: str
