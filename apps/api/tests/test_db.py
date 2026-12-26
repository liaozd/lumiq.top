"""需要 PostgreSQL 的测试：设置了 TEST_DATABASE_URL 才会跑。"""

import asyncio
import os
from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from lumiq_api.budget import limiter
from lumiq_api.db import session_scope
from lumiq_api.inquiries import service as inquiries
from lumiq_api.inquiries.service import InquiryError
from lumiq_api.models import UsageEvent

TABLES_IN_SCHEMA = (
    "select table_name from information_schema.tables where table_schema = current_schema()"
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"), reason="需要 TEST_DATABASE_URL"
)


async def test_migration_creates_all_tables(db):
    """对空库执行迁移，得到全部表；降级后清空。迁移跑在测试库的默认 schema 上。"""
    from alembic.config import Config

    from alembic import command

    url = os.environ["TEST_DATABASE_URL"]
    config = Config("alembic.ini")
    # Alembic 的命令内部会 asyncio.run，不能在测试的事件循环里直接调用
    await asyncio.to_thread(command.upgrade, config, "head")
    admin = create_async_engine(url)
    try:
        async with admin.connect() as conn:
            rows = await conn.execute(text(TABLES_IN_SCHEMA))
        assert {r[0] for r in rows} >= {
            "usage_events",
            "daily_counters",
            "inquiries",
            "alembic_version",
        }
    finally:
        await admin.dispose()
        await asyncio.to_thread(command.downgrade, config, "base")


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
    assert saved["tokens"] == 42 and saved["ip_hash"] == "abcd"
    assert not any(isinstance(v, str) and len(v) > 40 for v in saved.values())


async def test_cleanup_removes_old_rows(db):
    old = date.today() - timedelta(days=40)
    await limiter.check_and_consume("t", "a", 5, old)
    assert await limiter.cleanup(date.today() - timedelta(days=30)) >= 1
    assert await limiter.current("t", "a", old) == 0


async def test_inquiry_submit_and_lifecycle(db):
    await inquiries.submit("张三", "a@example.com", "想做一套知识库问答", "h1", 2)
    await inquiries.submit("李四", "b@example.com", "第二条", "h1", 2)
    with pytest.raises(InquiryError) as error:
        await inquiries.submit("王五", "c@example.com", "第三条超限", "h1", 2)
    assert error.value.status == 429
    rows = await inquiries.list_inquiries("new", 10)
    assert [r.name for r in rows] == ["李四", "张三"]
    assert await inquiries.set_status(rows[0].id, "read")
    assert [r.name for r in await inquiries.list_inquiries("new", 10)] == ["张三"]
    assert await inquiries.set_status(rows[0].id, "archived")
    assert await inquiries.get_inquiry(rows[0].id) is not None


async def test_honeypot():
    assert inquiries.is_honeypot_filled("http://spam")
    assert not inquiries.is_honeypot_filled("") and not inquiries.is_honeypot_filled(None)


async def test_inquiry_without_database_is_not_ready(monkeypatch):
    monkeypatch.setattr(limiter, "database_url", lambda: None)
    monkeypatch.setattr(inquiries, "database_url", lambda: None)
    with pytest.raises(InquiryError) as error:
        await inquiries.submit("a", "a@example.com", "x", None, 5)
    assert error.value.status == 503


async def test_usage_summary_groups_by_kind(db):
    await limiter.record_usage(limiter.KIND_AGENT, "a", tokens=10)
    await limiter.record_usage(limiter.KIND_AGENT, "b", tokens=15)
    await limiter.record_usage(limiter.KIND_MCP, "a", tokens=0)
    summary = await limiter.usage_summary()
    assert summary == {"agent": {"requests": 2, "tokens": 25}, "mcp": {"requests": 1, "tokens": 0}}
