"""SQLite 下的循环调度器：用假任务和假时钟，不用等。"""

import asyncio
import logging
from datetime import date

import pytest

from lumiq_api.content.store import ContentStore
from lumiq_api.settings import get_settings
from lumiq_api.worker.app import LoopJob, LoopScheduler


class FakeDay:
    def __init__(self) -> None:
        self.day = date(2026, 12, 27)

    def __call__(self) -> date:
        return self.day

    def next(self) -> None:
        from datetime import timedelta

        self.day += timedelta(days=1)


def counting_job(calls: list[int], fail_first: bool = False):
    async def fn() -> None:
        calls.append(len(calls))
        if fail_first and len(calls) == 1:
            raise RuntimeError("boom")

    return fn


async def test_runs_once_at_start_then_every_interval():
    calls: list[int] = []
    s = LoopScheduler(clock=lambda: 0.0)
    s.add(LoopJob("t", counting_job(calls), every_seconds=300))

    await s.tick(0)  # 启动先跑一次
    await s.tick(299)
    await s.tick(300)
    await s.tick(599)
    await s.tick(600)
    assert calls == [0, 1, 2]


async def test_daily_job_runs_when_local_date_changes():
    calls: list[int] = []
    day = FakeDay()
    s = LoopScheduler(clock=lambda: 0.0, today=day)
    s.add(LoopJob("daily", counting_job(calls), daily=True))

    await s.tick(0)
    await s.tick(300)  # 同一天，不再跑
    day.next()
    await s.tick(600)
    assert calls == [0, 1]


async def test_skips_while_previous_run_is_in_progress(caplog):
    """和 procrastinate 的 lock 对齐：上一次没跑完，下一次直接跳过，不并发。"""
    started = asyncio.Event()
    release = asyncio.Event()
    running: list[int] = []

    async def slow() -> None:
        running.append(1)
        started.set()
        await release.wait()

    s = LoopScheduler(clock=lambda: 0.0)
    s.add(LoopJob("slow", slow, every_seconds=300))

    first = asyncio.create_task(s.tick(0))
    await started.wait()
    with caplog.at_level(logging.WARNING):
        await s.tick(300)
    assert running == [1]
    assert "跳过" in caplog.text

    release.set()
    await first
    assert running == [1]
    assert s._running == set()


async def test_daily_job_is_not_rerun_while_one_is_still_running():
    """日任务同样不并发：还在跑的时候日期变了也不重复跑，刚跑完的那次算当天的。"""
    started = asyncio.Event()
    release = asyncio.Event()
    calls: list[int] = []

    async def slow() -> None:
        calls.append(1)
        started.set()
        await release.wait()

    day = FakeDay()
    s = LoopScheduler(clock=lambda: 0.0, today=day)
    s.add(LoopJob("slow", slow, daily=True))

    first = asyncio.create_task(s.tick(0))
    await started.wait()
    day.next()
    await s.tick(600)
    assert len(calls) == 1

    release.set()
    await first
    await s.tick(900)
    assert len(calls) == 1
    assert s._last_daily == day()


async def test_continues_after_exception(caplog):
    calls: list[int] = []
    s = LoopScheduler(clock=lambda: 0.0)
    s.add(LoopJob("flaky", counting_job(calls, fail_first=True), every_seconds=300))

    with caplog.at_level(logging.ERROR):
        await s.tick(0)
    assert "flaky" in caplog.text
    await s.tick(300)
    assert len(calls) == 2
    assert s._running == set()


async def test_run_forever_polls_until_cancelled():
    calls: list[int] = []
    slept: list[float] = []

    async def fake_sleep(seconds: float) -> None:
        slept.append(seconds)
        if len(slept) == 3:
            raise asyncio.CancelledError()

    s = LoopScheduler(clock=lambda: 0.0, sleep=fake_sleep)
    s.add(LoopJob("t", counting_job(calls), every_seconds=300))
    with pytest.raises(asyncio.CancelledError):
        await s.run_forever()
    # 每次轮询都 tick 了，但只有第一次到点
    assert len(slept) == 3 and calls == [0]


async def test_loop_can_skip_the_run_at_start():
    calls: list[int] = []
    day = FakeDay()
    s = LoopScheduler(clock=lambda: 1000.0, today=day)
    s.add(LoopJob("every", counting_job(calls), every_seconds=300), run_at_start=False)
    s.add(LoopJob("daily", counting_job(calls), daily=True), run_at_start=False)
    await s.tick(1000)  # 启动时不跑
    await s.tick(1299)
    assert calls == []
    await s.tick(1300)  # 一个间隔之后才跑
    assert len(calls) == 1


async def test_embedded_worker_lifecycle(monkeypatch, db):
    """嵌在 web 里：有数据库就起一个后台 task，stop 之后不留残余；没有数据库就什么都不做。"""
    from lumiq_api.worker.app import EmbeddedWorker

    class NoHttp:
        pass

    worker = EmbeddedWorker(ContentStore(), NoHttp())  # type: ignore[arg-type]
    assert worker.start() is True and worker._task is not None
    await asyncio.sleep(0)  # 让 task 跑起来
    assert not worker._task.done()
    await worker.stop()
    assert worker._task is None

    monkeypatch.setattr("lumiq_api.worker.app.database_url", lambda: None)
    idle = EmbeddedWorker(ContentStore(), NoHttp())  # type: ignore[arg-type]
    assert idle.start() is False and idle._task is None
    await idle.stop()


def test_refresh_cron_snaps_to_whole_hours():
    from lumiq_api.worker.jobs import refresh_cron

    assert refresh_cron(6 * 3600) == "0 */6 * * *"
    assert refresh_cron(3600) == "0 */1 * * *"
    assert refresh_cron(12 * 3600) == "0 */12 * * *"
    assert refresh_cron(5 * 3600) == "0 */4 * * *"  # 离 4 和 6 一样近，取小的
    assert refresh_cron(300) == "0 */1 * * *"  # 不到一小时按一小时


def test_refresh_seconds_comes_from_settings():
    from lumiq_api.worker import jobs

    get_settings.cache_clear()
    try:
        assert jobs.refresh_seconds() == 6 * 3600
    finally:
        get_settings.cache_clear()
