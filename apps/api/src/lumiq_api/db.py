"""数据库接入。连接串来自 DATABASE_URL：生产是 PostgreSQL（支持 sslmode），本地和测试可以用 SQLite。
连接池用 SQLAlchemy 自带的。方言差异只收在这个文件里，业务代码不感知。
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

SQLITE_SCHEME = "sqlite"

_engine: AsyncEngine | None = None


def database_url() -> str | None:
    from .settings import get_settings

    return get_settings().database_url


def is_sqlite(url: str | None = None) -> bool:
    """连接串以 sqlite 开头就是 SQLite。只看协议头，不加别的开关。"""
    target = url if url is not None else database_url()
    return bool(target) and target.startswith(SQLITE_SCHEME)  # type: ignore[union-attr]


def build_engine(url: str) -> AsyncEngine:
    """按方言组装引擎。测试夹具也用它，保证和生产走同一套连接参数。"""
    if is_sqlite(url):
        engine = create_async_engine(url, connect_args={"timeout": 5})
        # WAL 让一个进程读的时候另一个进程还能写；web 和 worker 共用同一个文件时需要
        event.listens_for(engine.sync_engine, "connect")(_set_sqlite_pragmas)
        return engine
    return create_async_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        connect_args={"connect_timeout": 5},
    )


def _set_sqlite_pragmas(dbapi_connection, _record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def get_engine() -> AsyncEngine:
    """惰性创建引擎。没有配置数据库时调用它会抛错，调用方应先判断 database_url()。"""
    global _engine
    if _engine is None:
        url = database_url()
        if not url:
            raise RuntimeError("未配置 DATABASE_URL")
        _engine = build_engine(url)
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
    if is_sqlite(url):
        raise RuntimeError("队列只支持 PostgreSQL；SQLite 下由进程内的调度器代替")
    return url.replace("postgresql+psycopg://", "postgresql://", 1)
