from httpx import ASGITransport, AsyncClient

from lumiq_api.main import create_app

CANGJI = "https://www.lumiq.top/works/cangji/"


async def test_healthz_ok_and_readyz_reports_dependencies(client):
    c, _ = client
    assert (await c.get("/healthz")).status_code == 200
    ready = await c.get("/readyz")
    assert ready.status_code == 503
    checks = ready.json()["checks"]
    assert checks["database"] == "not_ready" and checks["model"] == "disabled"


async def test_content_is_503_before_index_loaded(client):
    c, _ = client
    assert (await c.get("/api/v1/works")).status_code == 503


def loaded(client, store):
    c, app = client
    app.state.store = store
    return c


async def test_list_and_detail(client, store):
    c = loaded(client, store)
    listed = await c.get("/api/v1/works", params={"lang": "zh"})
    assert listed.status_code == 200
    assert {w["slug"] for w in listed.json()} == {"cangji", "postflow"}
    assert all("body" not in w for w in listed.json())
    detail = await c.get("/api/v1/works/cangji")
    assert detail.status_code == 200 and "pgvector" in detail.json()["body"]
    assert detail.json()["url"] == CANGJI


async def test_detail_404_for_unknown_or_missing_language(client, store):
    c = loaded(client, store)
    missing = await c.get("/api/v1/works/nope")
    assert missing.status_code == 404 and "nope" in missing.json()["detail"]
    assert (await c.get("/api/v1/posts/cangji")).status_code == 404


async def test_write_methods_are_405(client, store):
    c = loaded(client, store)
    for method in ("post", "put", "delete", "patch"):
        assert (await getattr(c, method)("/api/v1/works")).status_code == 405


async def test_etag_and_304(client, store):
    c = loaded(client, store)
    first = await c.get("/api/v1/posts")
    etag = first.headers["etag"]
    again = await c.get("/api/v1/posts", headers={"If-None-Match": etag})
    assert again.status_code == 304 and again.content == b""
    other = await c.get("/api/v1/posts", headers={"If-None-Match": '"stale"'})
    assert other.status_code == 200


async def test_search_and_recommend(client, store):
    c = loaded(client, store)
    hits = (await c.get("/api/v1/search", params={"q": "拒答"})).json()
    assert [h["slug"] for h in hits] == ["constraints"]
    rec = (await c.get("/api/v1/recommend", params={"brief": "AI 持仓顾问 新闻检索"})).json()
    assert 1 <= len(rec) <= 3 and all(
        r["url"].startswith("https://www.lumiq.top/works/") for r in rec
    )


async def test_invalid_params_are_rejected(client, store):
    c = loaded(client, store)
    assert (await c.get("/api/v1/works", params={"lang": "fr"})).status_code == 422
    assert (await c.get("/api/v1/search", params={"q": ""})).status_code == 422


async def test_agent_route_absent_when_disabled(client):
    c, _ = client
    assert (await c.post("/api/v1/agent/chat", json={"message": "hi"})).status_code == 404
    assert (await c.get("/mcp")).status_code == 404


async def test_inquiries_without_database(client):
    c, _ = client
    payload = {"name": "a", "email": "a@example.com", "body": "hello"}
    not_ready = await c.post("/api/v1/inquiries", json=payload)
    assert not_ready.status_code == 503
    # 诱饵命中时不碰数据库，表现和成功一样
    trapped = await c.post("/api/v1/inquiries", json=payload | {"website": "http://spam"})
    assert trapped.status_code == 202
    assert (
        await c.post("/api/v1/inquiries", json=payload | {"email": "not-an-email"})
    ).status_code == 422


async def test_inquiries_cannot_be_read(client):
    c, _ = client
    assert (await c.get("/api/v1/inquiries")).status_code == 405


async def test_mcp_over_http(client, monkeypatch, store):
    """打开 MCP 后：两种地址都可用，列出五个只读工具，Host 不在白名单会被拒。"""
    c, app = client
    for name, value in {
        "ENABLE_MCP": "true",
        "DATABASE_URL": "postgresql+psycopg://nobody@127.0.0.1:1/none",
    }.items():
        monkeypatch.setenv(name, value)
    from lumiq_api.settings import get_settings

    get_settings.cache_clear()
    mcp_app = create_app()
    app.state.store = store
    mcp_app.state.store = store
    # create_app 在构建 MCP 时已经绑定了它自己的 store，这里把索引灌进去
    async with mcp_app.router.lifespan_context(mcp_app):
        async with AsyncClient(
            transport=ASGITransport(app=mcp_app), base_url="http://www.lumiq.top"
        ) as m:
            headers = {
                "Accept": "application/json, text/event-stream",
                "Content-Type": "application/json",
            }
            body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
            for path in ("/mcp", "/mcp/"):
                response = await m.post(path, json=body, headers=headers)
                assert response.status_code == 200, response.text
                assert {t["name"] for t in response.json()["result"]["tools"]} == {
                    "search_content",
                    "get_work",
                    "list_posts",
                    "get_post",
                    "recommend_works",
                }
            assert (
                await m.post("/mcp", json=body, headers={**headers, "Host": "evil.example"})
            ).status_code == 421
    get_settings.cache_clear()
