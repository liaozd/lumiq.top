"""定时任务的本体。只有这一份：生产的 procrastinate 和本地的循环调度器都调这里。"""

from collections.abc import Awaitable, Callable
from datetime import date, timedelta

from ..budget import limiter
from ..content.store import ContentStore
from ..settings import get_settings

# 和 procrastinate 那边的 cron（*/5 * * * *）保持一致
REFRESH_SECONDS = 300


async def refresh_content(store: ContentStore, http) -> None:
    """刷新已发布索引。失败就等下一次，旧的索引继续用。"""
    s = get_settings()
    await store.refresh(s.site_origin, s.static_dir, http)


async def daily_cleanup() -> None:
    """按天计数的键自带日期，新的一天自然从零开始。这里只清理 retention 之前的计数与用量。"""
    s = get_settings()
    await limiter.cleanup(date.today() - timedelta(days=s.usage_retention_days))


Job = Callable[[], Awaitable[None]]
