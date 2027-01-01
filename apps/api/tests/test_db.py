"""需要数据库的测试。

没设 TEST_DATABASE_URL 时跑在临时 SQLite 上，本机不装 PostgreSQL 也能跑完；
设了就跑在那个库上（CI 里是和生产同款的 PostgreSQL）。
"""

import asyncio
from datetime import date, timedelta

from sqlalchemy import inspect

from lumiq_api.budget import limiter
from lumiq_api.db import session_scope
from lumiq_api.models import UsageEvent


async def test_migration_creates_all_tables(db_url, monkeypatch, tmp_path):
    """对空库执行迁移，得到全部表；降级后清空。

    PostgreSQL 上迁移跑在测试库的默认 schema 上，和 `db` 夹具用的 lumiq_test 互不干扰。
    SQLite 没有 schema 可以隔离，所以迁移用单独的空文件。
    """
    from alembic.config import Config

    from alembic import command
    from lumiq_api.db import build_engine, is_sqlite
    from lumiq_api.settings import get_settings
    from tests.conftest import sqlite_url_to

    url = sqlite_url_to(tmp_path / "migrate.db") if is_sqlite(db_url) else db_url
    # Alembic 的 env.py 从 DATABASE_URL 读连接串；测试和 CI 只设了 TEST_DATABASE_URL
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    config = Config("alembic.ini")
    # Alembic 的命令内部会 asyncio.run，不能在测试的事件循环里直接调用
    await asyncio.to_thread(command.upgrade, config, "head")
    try:
        engine = build_engine(url)
        async with engine.connect() as conn:
            names = await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
        await engine.dispose()
        assert names >= {"usage_events", "daily_counters", "alembic_version"}
        assert "inquiries" not in names
    finally:
        await asyncio.to_thread(command.downgrade, config, "base")
        get_settings.cache_clear()


async def test_rate_limit_is_counted_per_day(db):
    day = date(2026, 12, 26)
    results = [await limiter.check_and_consume("t", "a", 3, day) for _ in range(4)]
    assert results == [True, True, True, False]
    assert await limiter.current("t", "a", day) == 4
    assert await limiter.current("t", "a", day + timedelta(days=1)) == 0


async def test_rate_limit_is_per_scope(db):
    day = date(2026, 12, 26)
    assert await limiter.check_and_consume("t", "a", 1, day)
    assert await limiter.check_and_consume("t", "b", 1, day)
    assert not await limiter.check_and_consume("t", "a", 1, day)


async def test_token_budget_reserve_and_rollback(db):
    day = date(2026, 12, 26)
    assert await limiter.reserve_tokens(600, 1000, day)
    assert not await limiter.reserve_tokens(600, 1000, day)
    # 被拒绝的那次预留要撤销
    async with session_scope() as session:
        from sqlalchemy import select

        from lumiq_api.models import DailyCounter

        value = await session.scalar(select(DailyCounter.value).where(DailyCounter.day == day))
    assert value == 600


async def test_usage_records_carry_no_text(db):
    await limiter.record_usage(limiter.KIND_AGENT, "abcd", tokens=42, latency_ms=120)
    async with session_scope() as session:
        from sqlalchemy import select

        rows = (await session.scalars(select(UsageEvent))).all()
    assert len(rows) == 1
    saved = {c.name: getattr(rows[0], c.name) for c in UsageEvent.__table__.columns}
    assert saved["tokens"] == 42 and saved["client_ip"] == "abcd"
    assert not any(isinstance(v, str) and len(v) > 40 for v in saved.values())


async def test_cleanup_removes_old_rows(db):
    old = date.today() - timedelta(days=40)
    await limiter.check_and_consume("t", "a", 5, old)
    assert await limiter.cleanup(date.today() - timedelta(days=30)) >= 1
    assert await limiter.current("t", "a", old) == 0


async def test_usage_summary_groups_by_kind(db):
    await limiter.record_usage(limiter.KIND_AGENT, "a", tokens=10)
    await limiter.record_usage(limiter.KIND_AGENT, "b", tokens=15)
    await limiter.record_usage(limiter.KIND_MCP, "a", tokens=0)
    summary = await limiter.usage_summary()
    assert summary == {"agent": {"requests": 2, "tokens": 25}, "mcp": {"requests": 1, "tokens": 0}}
