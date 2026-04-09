from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.api.deps import require_platform_user
from agent_backend.core.errors import AppException
from agent_backend.core.responses import success_response
from agent_backend.db.models import User
from agent_backend.db.session import get_db_session
from agent_backend.schemas.users import UserCreate, UserRead, UserUpdate


router = APIRouter()


@router.post("/users")
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db_session),
):
    exists = await db.scalar(select(User).where(User.user_uid == payload.user_uid))
    if exists:
        raise AppException(status_code=400, code=4004, message="user already exists")

    user = User(**payload.model_dump())
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return success_response(UserRead.model_validate(user).model_dump(mode="json"))


@router.get("/users")
async def list_users(
    _: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    total = await db.scalar(select(func.count()).select_from(User))
    stmt = (
        select(User)
        .order_by(User.updated_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    records = list((await db.scalars(stmt)).all())
    return success_response(
        {
            "total": total or 0,
            "list": [UserRead.model_validate(item).model_dump(mode="json") for item in records],
        }
    )


@router.get("/users/{user_uid}")
async def get_user(
    user_uid: str,
    _: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    user = await db.scalar(select(User).where(User.user_uid == user_uid))
    if not user:
        raise AppException(status_code=404, code=4001, message="user not found")
    return success_response(UserRead.model_validate(user).model_dump(mode="json"))


@router.put("/users/{user_uid}")
async def update_user(
    user_uid: str,
    payload: UserUpdate,
    _: User = Depends(require_platform_user),
    db: AsyncSession = Depends(get_db_session),
):
    user = await db.scalar(select(User).where(User.user_uid == user_uid))
    if not user:
        raise AppException(status_code=404, code=4001, message="user not found")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, field, value)

    await db.commit()
    await db.refresh(user)
    return success_response(UserRead.model_validate(user).model_dump(mode="json"))

