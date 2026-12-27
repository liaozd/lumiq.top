"""Agent 的 HTTP 接口：用脚本化的模型走通 SSE，并验证三类硬限制都在调用模型之前生效。

和 test_db.py 一样，没设 TEST_DATABASE_URL 时跑在临时 SQLite 上。
"""

import json

import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from lumiq_api.agent.graph import ModelResult
from lumiq_api.budget import limiter
from lumiq_api.main import create_app
from lumiq_api.settings import get_settings

CANGJI = "https://www.lumiq.top/works/cangji/"


class ScriptedModel:
    def __init__(self) -> None:
        self.calls = 0

    async def complete(self, system: str, user: str) -> ModelResult:
        self.calls += 1
        return ModelResult(
            text=f"数据量小的时候直接用 PostgreSQL 加 pgvector 就够了。[仓记]({CANGJI})",
            prompt_tokens=500,
            completion_tokens=100,
        )


@pytest_asyncio.fixture
async def agent_client(store, db, db_url, monkeypatch):
    for name, value in {
        "ENABLE_AGENT": "true",
        "EMBEDDED_WORKER": "false",
        "DATABASE_URL": db_url,
        "LLM_API_KEY": "test-key",
        "LLM_MODEL": "test-model",
        "LLM_BASE_URL": "http://127.0.0.1:9/v1",
        "AGENT_REQUESTS_PER_IP_PER_DAY": "3",
        "AGENT_DAILY_TOKEN_BUDGET": "50000",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    model = ScriptedModel()
    monkeypatch.setattr("lumiq_api.api.agent.build_model", lambda: model)
    app = create_app()
    app.state.store = store
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        async with app.router.lifespan_context(app):
            yield c, model
    get_settings.cache_clear()


def events(text: str) -> list[tuple[str, dict]]:
    out = []
    for block in text.split("\n\n"):
        name = next((line[7:] for line in block.splitlines() if line.startswith("event: ")), None)
        data = next((line[6:] for line in block.splitlines() if line.startswith("data: ")), None)
        if name and data:
            out.append((name, json.loads(data)))
    return out


async def test_chat_streams_status_then_answer(agent_client):
    c, model = agent_client
    response = await c.post("/api/v1/agent/chat", json={"message": "仓记为什么选 pgvector？"})
    assert response.status_code == 200 and response.headers["content-type"].startswith(
        "text/event-stream"
    )
    received = events(response.text)
    stages = [data["stage"] for name, data in received if name == "status"]
    assert stages == ["retrieving", "answering", "verifying"]
    answer = next(data for name, data in received if name == "answer")
    assert answer["refused"] is False and answer["citations"] == [CANGJI]
    assert received[-1][0] == "done" and model.calls == 1


async def test_per_ip_limit_stops_before_the_model(agent_client):
    c, model = agent_client
    for _ in range(3):
        assert (await c.post("/api/v1/agent/chat", json={"message": "你好"})).status_code == 200
    fourth = await c.post("/api/v1/agent/chat", json={"message": "你好"})
    assert fourth.status_code == 429 and fourth.json()["code"] == "budget_exhausted"
    assert model.calls == 3


async def test_global_token_budget_exhaustion(agent_client):
    c, model = agent_client
    get_settings().agent_daily_token_budget = 5000
    # 每次预留 1800 + 1000，预算 5000：第二次就触顶
    first = await c.post("/api/v1/agent/chat", json={"message": "你好"})
    assert first.status_code == 200
    second = await c.post("/api/v1/agent/chat", json={"message": "你好"})
    assert second.status_code == 429 and "额度" in second.json()["detail"]
    assert model.calls == 1


async def test_usage_has_no_conversation_text(agent_client):
    c, _ = agent_client
    await c.post("/api/v1/agent/chat", json={"message": "一句应该被忘掉的提问"})
    summary = await limiter.usage_summary()
    assert summary["agent"]["requests"] == 1 and summary["agent"]["tokens"] == 600
    stored = await _all_usage_text()
    assert "应该被忘掉" not in stored and "提问" not in stored


async def test_client_ip_is_stored_in_plain_text(agent_client):
    """站长决定不做脱敏：存的就是请求的来源地址本身，用来按地址限流。"""
    from sqlalchemy import select

    from lumiq_api.db import session_scope
    from lumiq_api.models import UsageEvent

    c, _ = agent_client
    await c.post("/api/v1/agent/chat", json={"message": "你好"})
    async with session_scope() as session:
        ips = (await session.scalars(select(UsageEvent.client_ip))).all()
    # 点分 IPv4 或带冒号的 IPv6，而不是一串 16 位十六进制的哈希
    assert ips and all(ip.count(".") == 3 or ":" in ip for ip in ips), ips


async def _all_usage_text() -> str:
    """用量表里所有列的文本拼起来。用 ORM 取值，不依赖某一种库的整行转文本语法。"""
    from sqlalchemy import select

    from lumiq_api.db import session_scope
    from lumiq_api.models import UsageEvent

    async with session_scope() as session:
        rows = (await session.scalars(select(UsageEvent))).all()
    return " ".join(str(getattr(r, c.name)) for r in rows for c in UsageEvent.__table__.columns)


async def test_agent_route_404_when_disabled(client):
    c, _ = client
    assert (await c.post("/api/v1/agent/chat", json={"message": "hi"})).status_code == 404
