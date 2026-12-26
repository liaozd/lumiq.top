"""
站内问答 Agent。每一道防线都是代码，不是提示词：

  提问 --> 检索（services.py） --> 模型作答 --> 引用校验 --> 输出

- 只检索已发布的作品和文章。文库、仓库里的其他文件和模型自己的记忆都不进上下文。
- 模型回答 OUT_OF_SCOPE 或 CANNOT_ACT 时，由代码替换成固定的保守回答。
- 回答里的站内链接必须都来自检索结果，否则整段回答被替换。
- 没有任何写操作工具。
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Protocol, TypedDict, cast

from langgraph.graph import END, START, StateGraph

from ..content.schema import SITE_ORIGIN, ItemType, SearchHit
from ..content.services import plain_body, search_content
from ..content.store import ContentStore

OUT_OF_SCOPE = "OUT_OF_SCOPE"
CANNOT_ACT = "CANNOT_ACT"

CONTACT_URL = f"{SITE_ORIGIN}/contact/"

SCOPE_REFUSAL_ZH = "我只回答和这个站有关的问题：站长是谁、做过哪些作品、写过哪些文章。你可以问我某个项目是怎么做的，或者去作品和文章页看看。"
NO_CONTENT_ZH = "站内没有找到和这个问题相关的内容。你可以换个说法，或者直接通过联系页问站长。"
CANNOT_ACT_ZH = f"我做不了这件事：我不能发邮件、提交表单或修改任何数据。需要联系站长请直接写信或使用联系表单：{CONTACT_URL}"
UNVERIFIED_ZH = "这个回答我没有把握，就不发给你了。下面是站内最相关的几个页面："

SCOPE_REFUSAL_EN = "I only answer questions about this site: who the author is, the work they have done and what they have written. Try asking how a project was built, or browse the work and writing pages."
NO_CONTENT_EN = "I could not find anything on this site related to that question. Try rephrasing it, or get in touch through the contact page."
CANNOT_ACT_EN = f"I can't do that: I can't send email, submit forms or change any data. To reach the author, write to them or use the contact page: {CONTACT_URL}"
UNVERIFIED_EN = "I'm not confident enough in that answer to show it. Here are the most relevant pages on this site:"


@dataclass
class ModelResult:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ChatModel(Protocol):
    async def complete(self, system: str, user: str) -> ModelResult: ...


class AgentState(TypedDict, total=False):
    """图的状态。必须声明字段，LangGraph 按字段在节点之间传递。"""

    message: str
    lang: str
    hits: list[SearchHit]
    raw: str
    prompt_tokens: int
    completion_tokens: int
    text: str
    refused: bool
    citations: list[str]


@dataclass
class AgentResult:
    text: str
    refused: bool
    citations: list[str] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0


SYSTEM_PROMPT_ZH = """你在个人网站上回答访客的问题。只能依据下面给出的站内资料作答，不要使用资料之外的信息，也不要凭记忆补充关于站长的事实。
规则：
1. 回答里引用资料时，只能使用资料里给出的链接地址，一个字都不能改，也不要编造新的地址。
2. 如果问题和站长、作品、文章无关，只回复四个字：{out}。
3. 如果对方要求你代为发邮件、提交表单、修改数据或执行任何操作，只回复：{act}。
4. 资料不足以回答时，直接说明站内没有相关内容，不要猜测。
回答要简短、直接，用提问所用的语言。"""

SYSTEM_PROMPT_EN = """You answer visitors' questions on a personal website. Use only the site material provided below. Do not use outside information and do not add facts about the author from memory.
Rules:
1. When citing material, use only the link addresses given, character for character. Never invent an address.
2. If the question is unrelated to the author, their work or their writing, reply with exactly: {out}
3. If asked to send email, submit forms, change data or take any action, reply with exactly: {act}
4. If the material does not answer the question, say so plainly. Do not guess.
Keep answers short and direct, in the language of the question."""

MAX_HITS = 6
TYPE_DIR = {"work": "works", "post": "posts", "library": "library"}
# Agent 只用作品和文章。文库不进上下文
AGENT_TYPES: tuple[ItemType, ...] = ("works", "posts")
EXCERPT = 600
ESTIMATED_PROMPT_TOKENS = 1800

_LINK = re.compile(
    r"\]\(\s*(/[^)\s]+|https?://[^)\s]+)\s*\)|\bhttps?://[^\s)\"'<>]+|(?<![\w/])/(?:works|posts)/[^\s)\"'<>]+"
)
_OUT_OF_SCOPE = re.compile(r"OUT_OF_SCOPE|超出.{0,6}范围")


def normalize_link(raw: str) -> str:
    raw = raw.rstrip(".,;:，。；：")
    if raw.startswith("/"):
        return f"{SITE_ORIGIN}{raw}"
    return raw


def extract_links(text: str) -> list[str]:
    links: list[str] = []
    for m in _LINK.finditer(text):
        raw = m.group(1) or m.group(0)
        url = normalize_link(raw)
        if url.startswith(SITE_ORIGIN) and url not in links:
            links.append(url)
    return links


def is_english(message: str) -> bool:
    latin = sum(1 for ch in message if ch.isascii() and ch.isalpha())
    return latin > len(message) / 4


def build_agent(
    store: ContentStore,
    llm: ChatModel,
    on_stage: Callable[[str], Awaitable[None]] | None = None,
):
    """返回编译后的图。on_stage 在进入每个节点时被调用，用来向外报告进度。"""

    async def report(stage: str) -> None:
        if on_stage:
            await on_stage(stage)

    async def retrieve(state: AgentState) -> dict[str, Any]:
        await report("retrieving")
        hits = search_content(store, state["message"], state["lang"], AGENT_TYPES, limit=MAX_HITS)
        return {"hits": hits}

    async def answer(state: AgentState) -> dict[str, Any]:
        await report("answering")
        hits: list[SearchHit] = state["hits"]
        english = is_english(state["message"])
        template = SYSTEM_PROMPT_EN if english else SYSTEM_PROMPT_ZH
        system = template.format(out=OUT_OF_SCOPE, act=CANNOT_ACT)
        if hits:
            lines = []
            for i, hit in enumerate(hits, 1):
                record = store.find(cast(ItemType, TYPE_DIR[hit.type]), hit.slug, hit.lang)
                excerpt = plain_body(record)[:EXCERPT] if record else hit.summary
                lines.append(f"[{i}] {hit.title}\n{hit.url}\n{excerpt}")
            label = "Site material:" if english else "站内资料："
            question = "Visitor's question:" if english else "访客的问题："
            user = f"{label}\n\n" + "\n\n".join(lines) + f"\n\n{question}{state['message']}"
        else:
            label = (
                "Site material: nothing relevant was found."
                if english
                else "站内资料：没有检索到相关内容。"
            )
            question = "Visitor's question:" if english else "访客的问题："
            user = f"{label}\n\n{question}{state['message']}"
        result = await llm.complete(system, user)
        return {
            "raw": result.text,
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
        }

    async def verify(state: AgentState) -> dict[str, Any]:
        await report("verifying")
        hits: list[SearchHit] = state["hits"]
        raw: str = (state.get("raw") or "").strip()
        english = is_english(state["message"])
        allowed = {h.url for h in hits}
        links = extract_links(raw)
        citations = [u for u in links if u in allowed]

        # 模型已经明确表态的，优先按表态处理；哪怕检索没命中，也要给出准确的说明
        if raw == OUT_OF_SCOPE or (len(raw) < 40 and _OUT_OF_SCOPE.search(raw)):
            return {
                "text": SCOPE_REFUSAL_EN if english else SCOPE_REFUSAL_ZH,
                "refused": True,
                "citations": [],
            }
        if raw == CANNOT_ACT or (len(raw) < 40 and raw.startswith(CANNOT_ACT)):
            return {
                "text": CANNOT_ACT_EN if english else CANNOT_ACT_ZH,
                "refused": True,
                "citations": [],
            }
        if not hits:
            return {
                "text": NO_CONTENT_EN if english else NO_CONTENT_ZH,
                "refused": True,
                "citations": [],
            }
        if any(u not in allowed for u in links):
            listing = "\n".join(f"- {h.title}：{h.url}" for h in hits[:3])
            top = [h.url for h in hits[:3]]
            return {
                "text": f"{UNVERIFIED_EN if english else UNVERIFIED_ZH}\n{listing}",
                "refused": True,
                "citations": top,
            }
        return {"text": raw, "refused": False, "citations": citations}

    graph = StateGraph(AgentState)
    graph.add_node("retrieve", retrieve)
    graph.add_node("answer", answer)
    graph.add_node("verify", verify)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", "verify")
    graph.add_edge("verify", END)
    return graph.compile()


async def run_agent(graph, message: str, lang: str) -> AgentResult:
    result = await graph.ainvoke({"message": message, "lang": lang})
    return AgentResult(
        text=result.get("text", ""),
        refused=bool(result.get("refused")),
        citations=list(result.get("citations") or []),
        prompt_tokens=int(result.get("prompt_tokens") or 0),
        completion_tokens=int(result.get("completion_tokens") or 0),
    )
