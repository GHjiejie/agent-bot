from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from agent_backend.core.config import get_settings
from agent_backend.db.base import Base


@lru_cache
def get_engine():
    settings = get_settings()
    url = make_url(settings.database_url)
    if url.get_backend_name().startswith("sqlite") and url.database:
        Path(url.database).expanduser().parent.mkdir(parents=True, exist_ok=True)

    return create_async_engine(settings.database_url, future=True, echo=False)


@lru_cache
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


async def get_db_session():
    session_factory = get_session_factory()
    async with session_factory() as session:
        yield session


async def init_db() -> None:
    engine = get_engine()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def close_engine() -> None:
    engine = get_engine()
    await engine.dispose()


def reset_session_resources() -> None:
    get_engine.cache_clear()
    get_session_factory.cache_clear()

