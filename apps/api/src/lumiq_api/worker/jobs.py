"""定时任务的本体。只有这一份：生产的 procrastinate 和本地的循环调度器都调这里。"""

from collections.abc import Awaitable, Callable
from datetime import date, timedelta

from ..budget import limiter
from ..content.store import ContentStore
from ..settings import get_settings

# cron 只能按整点表示，间隔换算成离得最近的这些小时数之一
CRON_HOURS = (1, 2, 3, 4, 6, 8, 12)


def refresh_seconds() -> int:
    """刷新间隔，来自 CONTENT_REFRESH_SECONDS，最少一分钟。两个调度器都以它为准。"""
    return max(60, get_settings().content_refresh_seconds)


def refresh_cron(seconds: int) -> str:
    """把间隔换算成整点的 cron 表达式，给 procrastinate 用：6 小时 → 0 */6 * * *。"""
    hours = max(1, round(seconds / 3600))
    nearest = min(CRON_HOURS, key=lambda h: (abs(h - hours), h))
    return f"0 */{nearest} * * *"


async def refresh_content(store: ContentStore, http) -> None:
    """刷新已发布索引。失败就等下一次，旧的索引继续用。"""
    s = get_settings()
    await store.refresh(s.site_origin, s.static_dir, http)


async def daily_cleanup() -> None:
    """按天计数的键自带日期，新的一天自然从零开始。这里只清理 retention 之前的计数与用量。"""
    s = get_settings()
    await limiter.cleanup(date.today() - timedelta(days=s.usage_retention_days))


Job = Callable[[], Awaitable[None]]
