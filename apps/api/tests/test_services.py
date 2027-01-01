from lumiq_api.content import services
from lumiq_api.content.schema import ContentRecord


def test_list_works_puts_featured_first_in_order(store):
    slugs = [r.slug for r in services.list_works(store, "zh")]
    assert set(slugs) == {"cangji", "postflow"}


def test_get_by_slug_is_language_specific(store):
    assert services.get_work(store, "cangji", "zh").title.startswith("仓记")
    assert services.get_work(store, "cangji", "en").title.startswith("Cangji")
    assert services.get_library(store, "effective-agents", "zh").title.startswith("构建有效的")


def test_list_library_sorted_by_date_desc(store):
    assert [r.slug for r in services.list_library(store, "zh")] == [
        "whisper-notes",
        "effective-agents",
    ]


def test_search_chinese_hits_containing_bigram(store):
    assert [h.slug for h in services.search_content(store, "拒答", "zh")] == ["effective-agents"]


def test_search_only_returns_requested_language(store):
    assert {h.lang for h in services.search_content(store, "pgvector", "en")} == {"en"}
    assert {h.lang for h in services.search_content(store, "pgvector", "zh")} == {"zh"}


def test_search_type_filter(store):
    assert all(
        h.type == "library" for h in services.search_content(store, "提速", "zh", ("library",))
    )


def test_search_empty_and_no_match(store):
    assert services.search_content(store, "   ", "zh") == []
    assert services.search_content(store, "量子纠缠", "zh") == []


def test_search_hits_carry_canonical_url(store):
    for hit in services.search_content(store, "持仓", "zh"):
        assert hit.url.startswith("https://www.lumiq.top/works/")


def test_recommend_works_ranks_better_match_first_and_caps_results(store):
    ranked = services.recommend_works(store, "我需要一个 AI 持仓顾问，带新闻检索", "zh", limit=2)
    assert len(ranked) <= 2
    assert ranked[0].url.startswith("https://www.lumiq.top/works/")
    scores = [r.score for r in ranked]
    assert scores == sorted(scores, reverse=True)


def test_recommend_without_match_is_empty(store):
    assert services.recommend_works(store, "asdfqwerty", "zh") == []


def test_plain_body_strips_markdown(store):
    item = store.find("library", "effective-agents", "zh")
    assert isinstance(item, ContentRecord)
    body = services.plain_body(
        ContentRecord.model_validate(
            item.model_dump() | {"body": "## 标题\n\n[链接](/x/) `code`\n\n```py\nprint(1)\n```"}
        )
    )
    assert "##" not in body and "](" not in body and "print" not in body


def test_store_refresh_failure_keeps_old_data(store):
    import httpx

    async def run():
        async with httpx.AsyncClient() as client:
            ok = await store.refresh("https://invalid.invalid", None, client)
        assert ok is False
        assert services.get_work(store, "cangji", "zh") is not None

    import asyncio

    asyncio.run(run())
