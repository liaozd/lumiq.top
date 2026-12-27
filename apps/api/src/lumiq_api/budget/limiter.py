"""
限流与预算。全部落在数据库的按天计数表上，先扣后用。
没有数据库时所有检查都返回 False：功能"未就绪"，而不是放行。
"""

from datetime import UTC, date, datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects import postgresql, sqlite

from ..db import database_url, get_engine, session_scope
from ..models import DailyCounter, UsageEvent

KIND_AGENT = "agent"
KIND_INQUIRY = "inquiry"
KIND_MCP = "mcp"


def today() -> date:
    return datetime.now(UTC).date()


def day_key(name: str, scope: str, day: date) -> str:
    """按天滚动的限流键。scope 一般是客户端地址。"""
    return f"{name}:{scope}:{day.isoformat()}"


def _upsert(table):
    """计数表的 upsert。两种库的写法同名，只是模块不同，按当前引擎的方言选。"""
    module = sqlite if get_engine().dialect.name == "sqlite" else postgresql
    return module.insert(table)


async def check_and_consume(name: str, scope: str, limit: int, day: date | None = None) -> bool:
    """先扣后用：计数加一后超过上限就拒绝。没有数据库时返回 False。"""
    if not database_url():
        return False
    day = day or today()
    key = day_key(name, scope, day)
    async with session_scope() as session:
        await session.execute(
            _upsert(DailyCounter)
            .values(day=day, key=key, value=1)
            .on_conflict_do_update(
                index_elements=[DailyCounter.day, DailyCounter.key],
                set_={"value": DailyCounter.value + 1},
            )
        )
        await session.commit()
    return await current(name, scope, day) <= limit


async def current(name: str, scope: str, day: date | None = None) -> int:
    if not database_url():
        return 0
    day = day or today()
    async with session_scope() as session:
        value = await session.scalar(
            select(DailyCounter.value).where(
                DailyCounter.day == day, DailyCounter.key == day_key(name, scope, day)
            )
        )
    return int(value or 0)


async def peek_global_tokens(day: date | None = None) -> int:
    """全站当日已用的 token 数，从用量表汇总。"""
    if not database_url():
        return 0
    day = day or today()
    async with session_scope() as session:
        value = await session.scalar(
            select(func.coalesce(func.sum(UsageEvent.tokens), 0)).where(
                UsageEvent.day == day, UsageEvent.kind == KIND_AGENT
            )
        )
    return int(value or 0)


async def add_tokens(count: int, day: date | None = None) -> None:
    if not database_url() or count <= 0:
        return
    day = day or today()
    async with session_scope() as session:
        await session.execute(
            update(DailyCounter)
            .where(
                DailyCounter.day == day, DailyCounter.key == day_key("agent_tokens", "global", day)
            )
            .values(value=DailyCounter.value + count)
        )
        await session.commit()


async def reserve_tokens(count: int, budget: int, day: date | None = None) -> bool:
    """预算先扣后用：先加上预计用量，超了就撤销并拒绝。"""
    if not database_url():
        return False
    day = day or today()
    key = day_key("agent_tokens", "global", day)
    async with session_scope() as session:
        await session.execute(
            _upsert(DailyCounter)
            .values(day=day, key=key, value=count)
            .on_conflict_do_update(
                index_elements=[DailyCounter.day, DailyCounter.key],
                set_={"value": DailyCounter.value + count},
            )
        )
        value = await session.scalar(
            select(DailyCounter.value).where(DailyCounter.day == day, DailyCounter.key == key)
        )
        if int(value or 0) > budget:
            await session.execute(
                update(DailyCounter)
                .where(DailyCounter.day == day, DailyCounter.key == key)
                .values(value=DailyCounter.value - count)
            )
            await session.commit()
            return False
        await session.commit()
        return True


async def record_usage(
    kind: str, client_ip: str | None, tokens: int = 0, latency_ms: int | None = None
) -> None:
    """记一次调用。只有次数、token、耗时和客户端地址，没有任何文本。"""
    if not database_url():
        return
    async with session_scope() as session:
        session.add(
            UsageEvent(
                day=today(), kind=kind, client_ip=client_ip, tokens=tokens, latency_ms=latency_ms
            )
        )
        await session.commit()


async def cleanup(before: date) -> int:
    """删除 retention 之前的用量与计数。"""
    if not database_url():
        return 0
    async with session_scope() as session:
        a = await session.execute(delete(UsageEvent).where(UsageEvent.day < before))
        b = await session.execute(delete(DailyCounter).where(DailyCounter.day < before))
        await session.commit()
    return int(getattr(a, "rowcount", 0) or 0) + int(getattr(b, "rowcount", 0) or 0)


async def usage_summary(day: date | None = None) -> dict[str, dict[str, int]]:
    if not database_url():
        return {}
    day = day or today()
    async with session_scope() as session:
        rows = (
            await session.execute(
                select(UsageEvent.kind, func.count(), func.coalesce(func.sum(UsageEvent.tokens), 0))
                .where(UsageEvent.day == day)
                .group_by(UsageEvent.kind),
            )
        ).all()
    return {kind: {"requests": int(n), "tokens": int(t)} for kind, n, t in rows}
