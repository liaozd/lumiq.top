"""定时任务。`python -m lumiq_api.worker` 启动。

生产的数据库是 PostgreSQL：用 procrastinate 调度，不引入消息中间件。
本地和测试用 SQLite：procrastinate 跑不了，换成进程内的循环调度器。
两个调度器都只调 `jobs.py` 里的任务本体，见 `run_forever`。
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date

from procrastinate import App
from procrastinate.psycopg_connector import PsycopgConnector

from ..content.store import ContentStore
from ..db import database_url, is_sqlite, psycopg_conninfo
from ..settings import get_settings
from . import jobs
from .jobs import Job

logger = logging.getLogger(__name__)


def build_app(store: ContentStore, http) -> App:
    """PostgreSQL 下的调度器：procrastinate。任务带锁，上一次没跑完时下一次直接跳过。"""
    connector = PsycopgConnector(conninfo=psycopg_conninfo())
    app = App(connector=connector)

    @app.periodic(cron=jobs.refresh_cron(jobs.refresh_seconds()))
    @app.task(name="refresh_content", lock="content_refresh")
    async def refresh_content(timestamp: int | None = None) -> None:
        await jobs.refresh_content(store, http)

    @app.periodic(cron="5 0 * * *")
    @app.task(name="daily_cleanup", lock="daily_cleanup")
    async def daily_cleanup(timestamp: int | None = None) -> None:
        await jobs.daily_cleanup()

    return app


@dataclass
class LoopJob:
    name: str
    fn: Job
    every_seconds: float | None = None  # 固定间隔
    daily: bool = False  # 本地日期变了就跑一次


class LoopScheduler:
    """SQLite 下的调度器：进程内的循环，语义和 procrastinate 的 periodic + lock 对齐。

    - 启动时每个任务先跑一次
    - 同一任务上一次没跑完，下一次直接跳过
    - 任务抛异常只记日志，循环不停

    时钟和休眠都可以注入，测试用假的，不用等。
    """

    POLL_SECONDS = 15.0

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        today: Callable[[], date] = date.today,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        self._jobs: list[LoopJob] = []
        self._clock = clock
        self._today = today
        self._sleep = sleep
        self._running: set[str] = set()
        self._next_at: dict[str, float] = {}
        self._last_daily: date | None = None

    def add(self, job: LoopJob, run_at_start: bool = True) -> None:
        """run_at_start=False 用于嵌在 web 里的场景：web 启动时已经刷新过，不用再立刻跑一次。"""
        self._jobs.append(job)
        first = 0.0 if run_at_start else self._clock() + (job.every_seconds or 0)
        self._next_at[job.name] = first
        if job.daily and not run_at_start:
            self._last_daily = self._today()

    async def trigger(self, job: LoopJob) -> bool:
        """跑一次任务。上一次还没跑完就跳过，返回 False。"""
        if job.name in self._running:
            logger.warning("任务 %s 上一次还没跑完，跳过这一次", job.name)
            return False
        self._running.add(job.name)
        try:
            await job.fn()
        except Exception:
            logger.exception("任务 %s 失败，等下一次", job.name)
        finally:
            self._running.discard(job.name)
        return True

    async def tick(self, now: float | None = None) -> None:
        """检查一遍所有任务，到点的就跑。顺序执行，一个任务没跑完时不检查下一个。"""
        now = self._clock() if now is None else now
        for job in self._jobs:
            due = job.daily and self._last_daily != self._today()
            if job.every_seconds is not None:
                due = due or now >= self._next_at[job.name]
            if not due:
                continue
            ran = await self.trigger(job)
            if job.every_seconds is not None:
                self._next_at[job.name] = now + job.every_seconds
            # 被跳过的日任务不记日期，下一个 tick 会再试
            if job.daily and ran:
                self._last_daily = self._today()

    async def run_forever(self) -> None:
        while True:
            await self.tick()
            await self._sleep(self.POLL_SECONDS)


def build_loop(store: ContentStore, http, run_at_start: bool = True) -> LoopScheduler:
    """SQLite 下的调度器，任务和 procrastinate 那边一一对应。"""

    async def refresh() -> None:
        await jobs.refresh_content(store, http)

    scheduler = LoopScheduler()
    scheduler.add(
        LoopJob("refresh_content", refresh, every_seconds=jobs.refresh_seconds()), run_at_start
    )
    scheduler.add(LoopJob("daily_cleanup", jobs.daily_cleanup, daily=True), run_at_start)
    return scheduler


async def apply_schema() -> None:
    """把队列自己的表结构写进数据库。部署时执行一次，和 Alembic 迁移是两回事。

    队列库的 apply_schema 不幂等：表已存在时会因为类型重复而报错。所以先查有没有它的表。
    SQLite 下没有队列，也就没有队列的表：直接跳过，让本地的一键脚本不用判断后端。
    """
    if not database_url():
        raise SystemExit("需要配置 DATABASE_URL")
    if is_sqlite():
        print("SQLite 下由进程内的调度器代替队列，不需要队列的表，跳过")
        return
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


class EmbeddedWorker:
    """跑在 web 进程里的定时任务：只是一个后台 task，不用再起一个进程。

    uvicorn 必须是单进程（不要 --workers 或 --reload），否则定时任务会重复跑。
    """

    def __init__(self, store: ContentStore, http) -> None:
        self._store = store
        self._http = http
        self._task: asyncio.Task[None] | None = None

    def start(self) -> bool:
        """没有数据库就没有定时任务可跑，什么都不做。返回是否启动了。"""
        if not database_url():
            return False
        if is_sqlite():
            loop = build_loop(self._store, self._http, run_at_start=False)
            self._task = asyncio.create_task(loop.run_forever())
            logger.info(
                "定时任务已在 web 进程内启动：进程内调度器，每 %d 秒刷新",
                jobs.refresh_seconds(),
            )
        else:
            self._task = asyncio.create_task(self._run_queue())
            logger.info("定时任务已在 web 进程内启动：procrastinate")
        return True

    async def _run_queue(self) -> None:
        app = build_app(self._store, self._http)
        async with app.open_async():
            # 关掉它自己的信号处理：文档给"作为 async task 跑在更大应用里"的用法，信号由 uvicorn 接
            await app.run_worker_async(install_signal_handlers=False)

    async def stop(self) -> None:
        """取消后台 task 并等它结束。任务都是幂等的，中途被打断没有关系。"""
        if self._task is None:
            return
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)
        self._task = None


async def run_forever() -> None:
    if not database_url():
        raise SystemExit("worker 需要配置 DATABASE_URL")
    import httpx

    s = get_settings()
    s.assert_startup()
    store = ContentStore()
    async with httpx.AsyncClient(timeout=10) as http:
        if is_sqlite():
            # 启动时的首次刷新由调度器的"第一次 tick 就到点"完成
            logger.info(
                "SQLite：用进程内的调度器代替队列，每 %d 秒刷新一次", jobs.refresh_seconds()
            )
            await build_loop(store, http).run_forever()
            return
        await store.refresh(s.site_origin, s.static_dir, http)
        app = build_app(store, http)
        async with app.open_async():
            await app.run_worker_async()
