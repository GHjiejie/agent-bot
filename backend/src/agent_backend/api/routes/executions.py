from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.api.deps import require_platform_user
from agent_backend.core.errors import AppException
from agent_backend.core.responses import success_response
from agent_backend.db.models import (
    ChatSession,
    Execution,
    ExecutionEvent,
    ExecutionNode,
    SubagentRecord,
    ToolCall,
    User,
)
from agent_backend.db.session import get_db_session
from agent_backend.schemas.executions import (
    ExecutionEventRead,
    ExecutionNodeRead,
    ExecutionRead,
    StopExecutionRequest,
    SubagentRead,
    ToolCallRead,
)
from agent_backend.utils.datetime import utcnow


router = APIRouter()


async def _get_execution_by_uid(db: AsyncSession, execution_uid: str) -> Execution:
    execution = await db.scalar(
        select(Execution).where(Execution.execution_uid == execution_uid)
    )
    if not execution:
        raise AppException(status_code=404, code=4003, message="execution not found")
    return execution


@router.get("/executions/{execution_uid}")
async def get_execution(
    execution_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    row = await db.execute(
        select(
            Execution.execution_uid,
            Execution.response_id,
            ChatSession.session_uid,
            User.user_uid,
            Execution.trace_id,
            Execution.model,
            Execution.execution_status,
            Execution.finish_reason,
            Execution.error_code,
            Execution.error_message,
            Execution.started_at,
            Execution.ended_at,
        )
        .join(ChatSession, ChatSession.id == Execution.session_id)
        .join(User, User.id == Execution.user_id)
        .where(Execution.execution_uid == execution_uid)
    )
    result = row.one_or_none()
    if not result:
        raise AppException(status_code=404, code=4003, message="execution not found")
    if result.user_uid != current_user.user_uid:
        raise AppException(status_code=404, code=4003, message="execution not found")
    return success_response(ExecutionRead.model_validate(result._mapping).model_dump(mode="json"))


@router.get("/executions/{execution_uid}/events")
async def list_execution_events(
    execution_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    execution = await _get_execution_by_uid(db, execution_uid)
    if execution.user_id != current_user.id:
        raise AppException(status_code=404, code=4003, message="execution not found")
    stmt = (
        select(ExecutionEvent)
        .where(ExecutionEvent.execution_id == execution.id)
        .order_by(ExecutionEvent.seq_no.asc())
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        [ExecutionEventRead.model_validate(item).model_dump(mode="json") for item in records]
    )


@router.get("/executions/{execution_uid}/nodes")
async def list_execution_nodes(
    execution_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    execution = await _get_execution_by_uid(db, execution_uid)
    if execution.user_id != current_user.id:
        raise AppException(status_code=404, code=4003, message="execution not found")
    stmt = (
        select(ExecutionNode)
        .where(ExecutionNode.execution_id == execution.id)
        .order_by(ExecutionNode.started_at.asc())
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        [ExecutionNodeRead.model_validate(item).model_dump(mode="json") for item in records]
    )


@router.get("/executions/{execution_uid}/tools")
async def list_execution_tools(
    execution_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    execution = await _get_execution_by_uid(db, execution_uid)
    if execution.user_id != current_user.id:
        raise AppException(status_code=404, code=4003, message="execution not found")
    stmt = (
        select(ToolCall)
        .where(ToolCall.execution_id == execution.id)
        .order_by(ToolCall.started_at.asc())
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        [ToolCallRead.model_validate(item).model_dump(mode="json") for item in records]
    )


@router.get("/executions/{execution_uid}/subagents")
async def list_execution_subagents(
    execution_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    execution = await _get_execution_by_uid(db, execution_uid)
    if execution.user_id != current_user.id:
        raise AppException(status_code=404, code=4003, message="execution not found")
    stmt = (
        select(SubagentRecord)
        .where(SubagentRecord.execution_id == execution.id)
        .order_by(SubagentRecord.started_at.asc())
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        [SubagentRead.model_validate(item).model_dump(mode="json") for item in records]
    )


@router.post("/chat/stop")
async def stop_execution(
    payload: StopExecutionRequest,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    execution = await _get_execution_by_uid(db, payload.execution_uid)
    if execution.user_id != current_user.id:
        raise AppException(status_code=404, code=4003, message="execution not found")
    if execution.execution_status == "running":
        execution.execution_status = "stopped"
        execution.finish_reason = "stop"
        execution.ended_at = utcnow()
        session_record = await db.get(ChatSession, execution.session_id)
        if session_record:
            session_record.status = "stopped"
        await db.commit()
        await db.refresh(execution)

    return success_response(
        {
            "execution_uid": execution.execution_uid,
            "execution_status": execution.execution_status,
        }
    )
