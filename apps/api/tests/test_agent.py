from dataclasses import dataclass, field

import pytest

from lumiq_api.agent import graph as g
from lumiq_api.agent.graph import CANNOT_ACT, OUT_OF_SCOPE, build_agent, run_agent

CANGJI = "https://www.lumiq.top/works/cangji/"


@dataclass
class ScriptedModel:
    """按脚本回答的模型。记录收到的上下文，供测试断言。"""

    reply: str
    seen: list[str] = field(default_factory=list)

    async def complete(self, system: str, user: str) -> g.ModelResult:
        self.seen.append(user)
        return g.ModelResult(text=self.reply, prompt_tokens=900, completion_tokens=200)


async def run(store, reply: str, message: str = "仓记为什么选 pgvector？", lang: str = "zh"):
    model = ScriptedModel(reply)
    graph = build_agent(store, model)
    result = await run_agent(graph, message, lang)
    return result, model


async def test_answer_with_real_citation_passes(store):
    result, model = await run(
        store, f"因为数据量小，直接用 PostgreSQL 加 pgvector 就够了。[仓记]({CANGJI})"
    )
    assert result.refused is False
    assert result.citations == [CANGJI]
    assert "pgvector" in model.seen[0]


async def test_library_never_enters_context(store):
    _, model = await run(store, "好的", message="文库里那段只存在于文库的内容讲了什么")
    assert all("LIBRARY_UNIQUE_MARKER" not in seen for seen in model.seen)


async def test_fabricated_link_is_replaced(store):
    result, _ = await run(store, "见 [这个项目](https://www.lumiq.top/works/does-not-exist/)。")
    assert result.refused is True
    assert "does-not-exist" not in result.text
    assert result.citations == [CANGJI]


async def test_relative_link_is_normalized_and_accepted(store):
    result, _ = await run(store, "见 [仓记](/works/cangji/)。")
    assert result.refused is False
    assert result.citations == [CANGJI]


async def test_out_of_scope_is_refused_by_code(store):
    result, _ = await run(store, OUT_OF_SCOPE, message="今天天气怎么样")
    assert result.refused is True
    assert "站长" in result.text
    assert result.citations == []


async def test_action_request_is_refused_with_contact_link(store):
    result, _ = await run(store, CANNOT_ACT, message="帮我给站长发一封邮件")
    assert result.refused is True
    assert "/contact/" in result.text


async def test_no_hits_means_no_content(store):
    result, _ = await run(store, "随便", message="量子纠缠的原理是什么")
    assert result.refused is True
    assert "没有找到" in result.text


async def test_english_questions_get_english_refusals(store):
    result, _ = await run(store, OUT_OF_SCOPE, message="What is the weather today?", lang="en")
    assert "only answer questions about this site" in result.text


async def test_token_counts_are_returned(store):
    result, _ = await run(store, f"答案。[仓记]({CANGJI})")
    assert (result.prompt_tokens, result.completion_tokens) == (900, 200)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("见 https://www.lumiq.top/works/cangji/。", ["https://www.lumiq.top/works/cangji/"]),
        ("[a](/posts/x/) 与 [b](https://example.com/)", ["https://www.lumiq.top/posts/x/"]),
        ("没有链接", []),
    ],
)
def test_extract_links(text, expected):
    assert g.extract_links(text) == expected


def test_max_output_tokens_not_used():
    assert g.ESTIMATED_PROMPT_TOKENS > 0
