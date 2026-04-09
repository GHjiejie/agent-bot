from __future__ import annotations

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.core.errors import AppException
from agent_backend.core.security import validate_openai_auth
from agent_backend.db.models import User
from agent_backend.db.session import get_db_session


async def require_platform_user(
    db: AsyncSession = Depends(get_db_session),
    x_user_uid: str | None = Header(default=None, alias="X-User-Uid"),
) -> User:
    if not x_user_uid:
        raise AppException(status_code=401, code=4011, message="missing x-user-uid header")

    user = await db.scalar(select(User).where(User.user_uid == x_user_uid))
    if not user:
        raise AppException(status_code=404, code=4001, message="user not found")
    return user


openai_auth = Depends(validate_openai_auth)

