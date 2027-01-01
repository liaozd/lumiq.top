from lumiq_api.mcp.server import build_mcp

TOOLS = {"search_content", "get_work", "recommend_works"}


def unpack(result):
    return result.structured_content["result"]


async def test_only_the_three_read_only_tools_are_offered(store):
    mcp = build_mcp(store)
    tools = await mcp.list_tools()
    assert {t.name for t in tools} == TOOLS
    assert not any(word in t.name for word in ("delete", "write", "create", "post") for t in tools)


async def test_tool_and_rest_read_the_same_record(store):
    mcp = build_mcp(store)
    via_tool = unpack(await mcp.call_tool("get_work", {"slug": "cangji", "lang": "zh"}))
    via_service = store.find("works", "cangji", "zh")
    assert via_tool["title"] == via_service.title and via_tool["body"] == via_service.body


async def test_search_tool_returns_work_and_library_urls(store):
    mcp = build_mcp(store)
    hits = unpack(await mcp.call_tool("search_content", {"query": "拒答"}))
    assert [h["slug"] for h in hits] == ["effective-agents"]
    assert all(h["url"].startswith("https://www.lumiq.top/") for h in hits)
    rejected = unpack(await mcp.call_tool("search_content", {"query": "拒答", "type": "posts"}))
    assert rejected == []


async def test_recommend_caps_results(store):
    mcp = build_mcp(store)
    ranked = unpack(await mcp.call_tool("recommend_works", {"brief": "持仓顾问 检索", "limit": 50}))
    assert 1 <= len(ranked) <= 10
    assert all(r["url"].startswith("https://www.lumiq.top/") for r in ranked)


async def test_missing_slug_returns_null(store):
    mcp = build_mcp(store)
    assert unpack(await mcp.call_tool("get_work", {"slug": "nope"})) is None
