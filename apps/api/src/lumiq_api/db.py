"""数据库接入。连接串来自 DATABASE_URL，支持 sslmode；连接池用 SQLAlchemy 自带的。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

_engine: AsyncEngine | None = None


def database_url() -> str | None:
    from .settings import get_settings

    return get_settings().database_url


def get_engine() -> AsyncEngine:
    """惰性创建引擎。没有配置数据库时调用它会抛错，调用方应先判断 database_url()。"""
    global _engine
    if _engine is None:
        url = database_url()
        if not url:
            raise RuntimeError("未配置 DATABASE_URL")
        _engine = create_async_engine(
            url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            connect_args={"connect_timeout": 5},
        )
    return _engine


@asynccontextmanager
async def session_scope() -> AsyncIterator[AsyncSession]:
    factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    async with factory() as session:
        yield session


async def ping() -> bool:
    """数据库是否可用。任何异常都算不可用，不向上抛。"""
    if not database_url():
        return False
    try:
        async with session_scope() as session:
            await session.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def dispose() -> None:
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


def psycopg_conninfo() -> str:
    """给直接使用 psycopg 的库（比如队列）用的连接串：去掉 SQLAlchemy 的驱动后缀。"""
    url = database_url()
    if not url:
        raise RuntimeError("未配置 DATABASE_URL")
    return url.replace("postgresql+psycopg://", "postgresql://", 1)
