from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.api.deps import require_platform_user
from agent_backend.core.errors import AppException
from agent_backend.core.responses import success_response
from agent_backend.db.models import (
    ChatSession,
    Execution,
    ExecutionEvent,
    ExecutionNode,
    Message,
    SubagentRecord,
    ToolCall,
    User,
)
from agent_backend.db.session import get_db_session
from agent_backend.schemas.sessions import MessageRead, SessionCreate, SessionRead, SessionUpdate
from agent_backend.utils.ids import generate_uid


router = APIRouter()


async def _get_session_by_uid(db: AsyncSession, session_uid: str) -> ChatSession:
    result = await db.scalar(select(ChatSession).where(ChatSession.session_uid == session_uid))
    if not result:
        raise AppException(status_code=404, code=4002, message="session not found")
    return result


@router.post("/sessions")
async def create_session(
    payload: SessionCreate,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    if payload.user_uid != current_user.user_uid:
        raise AppException(status_code=400, code=4004, message="invalid request")

    user = await db.scalar(select(User).where(User.user_uid == payload.user_uid))
    if not user:
        raise AppException(status_code=404, code=4001, message="user not found")

    session_record = ChatSession(
        session_uid=generate_uid("sess"),
        user_id=user.id,
        title=payload.title,
        status="idle",
    )
    db.add(session_record)
    await db.commit()
    await db.refresh(session_record)
    return success_response(SessionRead.model_validate(session_record).model_dump(mode="json"))


@router.get("/sessions")
async def list_sessions(
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
    user_uid: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    if user_uid and user_uid != current_user.user_uid:
        raise AppException(status_code=400, code=4004, message="invalid request")

    target_user_uid = current_user.user_uid
    user = await db.scalar(select(User).where(User.user_uid == target_user_uid))
    if not user:
        raise AppException(status_code=404, code=4001, message="user not found")

    base_stmt = select(ChatSession).where(ChatSession.user_id == user.id)
    total = await db.scalar(select(func.count()).select_from(base_stmt.subquery()))
    stmt = (
        base_stmt.order_by(ChatSession.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        {
            "total": total or 0,
            "list": [SessionRead.model_validate(item).model_dump(mode="json") for item in records],
        }
    )


@router.get("/sessions/{session_uid}")
async def get_session(
    session_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    session_record = await _get_session_by_uid(db, session_uid)
    if session_record.user_id != current_user.id:
        raise AppException(status_code=404, code=4002, message="session not found")
    return success_response(SessionRead.model_validate(session_record).model_dump(mode="json"))


@router.put("/sessions/{session_uid}")
async def update_session(
    session_uid: str,
    payload: SessionUpdate,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    session_record = await _get_session_by_uid(db, session_uid)
    if session_record.user_id != current_user.id:
        raise AppException(status_code=404, code=4002, message="session not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(session_record, field, value)
    await db.commit()
    await db.refresh(session_record)
    return success_response(SessionRead.model_validate(session_record).model_dump(mode="json"))


@router.delete("/sessions/{session_uid}")
async def delete_session(
    session_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    session_record = await _get_session_by_uid(db, session_uid)
    if session_record.user_id != current_user.id:
        raise AppException(status_code=404, code=4002, message="session not found")
    execution_ids = list(
        (
            await db.scalars(
                select(Execution.id).where(Execution.session_id == session_record.id)
            )
        ).all()
    )
    if execution_ids:
        await db.execute(
            delete(ExecutionEvent).where(ExecutionEvent.execution_id.in_(execution_ids))
        )
        await db.execute(
            delete(ExecutionNode).where(ExecutionNode.execution_id.in_(execution_ids))
        )
        await db.execute(delete(ToolCall).where(ToolCall.execution_id.in_(execution_ids)))
        await db.execute(
            delete(SubagentRecord).where(SubagentRecord.execution_id.in_(execution_ids))
        )
        await db.execute(delete(Message).where(Message.execution_id.in_(execution_ids)))
        await db.execute(delete(Execution).where(Execution.id.in_(execution_ids)))

    await db.execute(delete(Message).where(Message.session_id == session_record.id))
    await db.delete(session_record)
    await db.commit()
    return success_response({"session_uid": session_uid, "deleted": True})


@router.get("/sessions/{session_uid}/messages")
async def list_messages(
    session_uid: str,
    current_user: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
):
    session_record = await _get_session_by_uid(db, session_uid)
    if session_record.user_id != current_user.id:
        raise AppException(status_code=404, code=4002, message="session not found")
    base_stmt = select(Message).where(Message.session_id == session_record.id)
    total = await db.scalar(select(func.count()).select_from(base_stmt.subquery()))
    stmt = (
        base_stmt.order_by(Message.created_at.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        {
            "total": total or 0,
            "list": [MessageRead.model_validate(item).model_dump(mode="json") for item in records],
        }
    )
