import json
import os
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from lumiq_api.budget import limiter
from lumiq_api.content.schema import ContentRecord
from lumiq_api.content.store import ContentStore
from lumiq_api.inquiries import service as inquiries
from lumiq_api.models import Base

FIXTURES = Path(__file__).parent / "fixtures"
DIR = {"work": "works", "post": "posts", "library": "library"}


def record(
    slug: str, type_: str, title: str, body: str, lang: str = "zh", **extra
) -> ContentRecord:
    return ContentRecord(
        slug=slug,
        type=type_,  # type: ignore[arg-type]
        lang=lang,  # type: ignore[arg-type]
        title=title,
        summary=extra.pop("summary", ""),
        date="2026-01-01",
        body=body,
        url=f"https://www.lumiq.top/{DIR[type_]}/{slug}/",
        **extra,
    )


@pytest.fixture
def store() -> ContentStore:
    """一份和线上内容形态一致的内存索引。"""
    return ContentStore.from_records(
        {
            "works": [
                record(
                    "cangji",
                    "work",
                    "仓记：面向个人投资者的 AI 持仓顾问",
                    "每天开盘前采集国家队 ETF 份额，用 pgvector 做新闻检索。",
                    summary="AI 持仓顾问",
                    stack=["Django", "pgvector"],
                ),
                record(
                    "cangji",
                    "work",
                    "Cangji: an AI portfolio advisor",
                    "Collects ETF share changes and retrieves news with pgvector.",
                    lang="en",
                ),
                record(
                    "postflow",
                    "work",
                    "PostFlow：桌面端 AI 内容流水线",
                    "WhisperX 转录，CPU 上 beam 从 5 降到 1。",
                    summary="桌面端 AI 内容流水线",
                ),
            ],
            "posts": [
                record(
                    "constraints",
                    "post",
                    "约束写进代码，别写在提示词里",
                    "引用校验不过就拒答。约束由代码执行。",
                    summary="约束由代码执行",
                ),
                record(
                    "whisper",
                    "post",
                    "CPU 上把 Whisper 提速 1.76 倍",
                    "beam 从 5 降到 1，300 秒素材从 355 秒降到 201 秒。",
                ),
            ],
            "library": [
                record(
                    "secret-notes",
                    "library",
                    "文库条目：不该进 Agent 上下文",
                    "LIBRARY_UNIQUE_MARKER 这段文字只存在于文库。",
                ),
            ],
        }
    )


@pytest.fixture
def tokenize_fixture() -> list[dict]:
    return json.loads((FIXTURES / "tokenize.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def db_url():
    """需要数据库的测试在设置了 TEST_DATABASE_URL 时才跑。"""
    import os

    return os.environ.get("TEST_DATABASE_URL")


@pytest.fixture
async def client(store, monkeypatch):
    """没有数据库、没有模型的应用：只验证内容接口、健康检查和未就绪的行为。"""

    from lumiq_api.main import create_app
    from lumiq_api.settings import get_settings

    for name in ("DATABASE_URL", "ENABLE_AGENT", "ENABLE_MCP", "IP_HASH_SALT"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        async with app.router.lifespan_context(app):
            yield c, app
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def db(monkeypatch):
    url = os.environ["TEST_DATABASE_URL"]
    monkeypatch.setattr(limiter, "database_url", lambda: url)
    monkeypatch.setattr(inquiries, "database_url", lambda: url)
    monkeypatch.setattr("lumiq_api.db._engine", None)
    monkeypatch.setattr("lumiq_api.db.database_url", lambda: url)
    admin = create_async_engine(url)
    async with admin.connect() as conn:
        await conn.execute(text("DROP SCHEMA IF EXISTS lumiq_test CASCADE"))
        await conn.execute(text("CREATE SCHEMA lumiq_test"))
        await conn.commit()
    await admin.dispose()
    scoped = create_async_engine(url, connect_args={"options": "-csearch_path=lumiq_test"})
    monkeypatch.setattr("lumiq_api.db._engine", scoped)
    async with scoped.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield scoped
    await scoped.dispose()
    admin = create_async_engine(url)
    async with admin.connect() as conn:
        await conn.execute(text("DROP SCHEMA lumiq_test CASCADE"))
        await conn.commit()
    await admin.dispose()
