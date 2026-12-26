"""定时任务：用 PostgreSQL 承载的队列调度，不引入消息中间件。`python -m lumiq_api.worker` 启动。"""

from datetime import date, timedelta

from procrastinate import App
from procrastinate.psycopg_connector import PsycopgConnector

from ..budget import limiter
from ..content.store import ContentStore
from ..db import database_url, psycopg_conninfo
from ..settings import get_settings


def build_app(store: ContentStore, http) -> App:
    connector = PsycopgConnector(conninfo=psycopg_conninfo())
    app = App(connector=connector)

    @app.periodic(cron="*/5 * * * *")
    @app.task(name="refresh_content", lock="content_refresh")
    async def refresh_content(timestamp: int | None = None) -> None:
        """刷新已发布索引。带锁：上一次没跑完时，下一次直接跳过，不会并发。"""
        s = get_settings()
        await store.refresh(s.site_origin, s.static_dir, http)

    @app.periodic(cron="5 0 * * *")
    @app.task(name="daily_cleanup", lock="daily_cleanup")
    async def daily_cleanup(timestamp: int | None = None) -> None:
        """按天计数的键自带日期，新的一天自然从零开始。这里只清理 retention 之前的计数与用量。"""
        s = get_settings()
        await limiter.cleanup(date.today() - timedelta(days=s.usage_retention_days))

    return app


async def apply_schema() -> None:
    """把队列自己的表结构写进数据库。部署时执行一次，和 Alembic 迁移是两回事。

    队列库的 apply_schema 不幂等：表已存在时会因为类型重复而报错。所以先查有没有它的表。
    """
    if not database_url():
        raise SystemExit("需要配置 DATABASE_URL")
    import httpx
    from sqlalchemy import text

    from ..db import session_scope

    async with session_scope() as session:
        exists = await session.scalar(text("select to_regclass('procrastinate_jobs') is not null"))
    if exists:
        print("队列的表结构已存在，跳过")
        return
    store = ContentStore()
    async with httpx.AsyncClient(timeout=10) as http:
        app = build_app(store, http)
        async with app.open_async():
            await app.schema_manager.apply_schema_async()
    print("队列的表结构已写入")


async def run_forever() -> None:
    if not database_url():
        raise SystemExit("worker 需要配置 DATABASE_URL")
    import httpx

    s = get_settings()
    s.assert_startup()
    store = ContentStore()
    async with httpx.AsyncClient(timeout=10) as http:
        await store.refresh(s.site_origin, s.static_dir, http)
        app = build_app(store, http)
        async with app.open_async():
            await app.run_worker_async()
