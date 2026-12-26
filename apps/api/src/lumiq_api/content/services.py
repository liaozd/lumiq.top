"""
唯一的内容实现。REST、MCP、Agent 都只调这里的函数，不各自写查询逻辑。
检索是词法匹配：量在几百篇以内，在内存里做足够。
"""

import re
from collections import Counter
from collections.abc import Iterable

from .schema import ContentRecord, ItemType, Recommendation, SearchHit
from .store import ContentStore
from .tokenize import tokenize

TITLE_WEIGHT = 5
SUMMARY_WEIGHT = 3
BODY_WEIGHT = 1
BODY_LIMIT = 2000


def plain_body(record: ContentRecord) -> str:
    """去掉 Markdown 标记只留文字。先处理代码块，再处理行内语法。"""
    text = re.sub(r"```[\s\S]*?```", " ", record.body)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[#>*_~|]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:BODY_LIMIT]


def _terms(record: ContentRecord) -> Counter[str]:
    return (
        Counter({t: TITLE_WEIGHT for t in tokenize(record.title)})
        + Counter({t: SUMMARY_WEIGHT for t in tokenize(record.summary)})
        + Counter({t: BODY_WEIGHT for t in tokenize(plain_body(record))})
    )


ALL_TYPES: tuple[ItemType, ...] = ("works", "posts", "library")


def _searchable(
    store: ContentStore, lang: str, types: Iterable[ItemType] | None
) -> list[ContentRecord]:
    wanted = tuple(types) if types else ALL_TYPES
    return [r for t in wanted for r in store.records(t, lang)]


def _query_terms(query: str) -> list[str]:
    terms = tokenize(query)
    if not terms:
        # 切不出词时退化为去空白的子串，避免整个查询被丢掉
        compact = re.sub(r"\s+", "", query.lower())
        terms = [compact] if compact else []
    return terms


def search_content(
    store: ContentStore,
    query: str,
    lang: str,
    types: Iterable[ItemType] | None = None,
    limit: int = 20,
) -> list[SearchHit]:
    terms = _query_terms(query)
    if not terms:
        return []
    scored: list[tuple[float, ContentRecord]] = []
    for record in _searchable(store, lang, types):
        weights = _terms(record)
        score = sum(weights.get(t, 0) for t in terms)
        # 覆盖度：命中的词占查询词的比例，避免只命中一个词的长文档排到前面
        if score:
            coverage = sum(1 for t in terms if weights.get(t, 0)) / len(terms)
            scored.append((score * (0.5 + coverage), record))
    scored.sort(key=lambda pair: (-pair[0], pair[1].slug))
    return [
        SearchHit(
            slug=r.slug, type=r.type, lang=r.lang, title=r.title, summary=r.summary, url=r.url
        )
        for _, r in scored[:limit]
    ]


def recommend_works(
    store: ContentStore, brief: str, lang: str, limit: int = 3
) -> list[Recommendation]:
    """按一段需求描述匹配案例。纯词法，不调用模型。"""
    hits = search_content(store, brief, lang, ("works",), limit=limit)
    out: list[Recommendation] = []
    for hit in hits:
        record = store.find("works", hit.slug, lang)
        if record is None:
            continue
        coverage = len({t for t in _query_terms(brief) if t in _terms(record)}) / max(
            1, len(_query_terms(brief))
        )
        out.append(
            Recommendation(
                slug=record.slug,
                title=record.title,
                summary=record.summary,
                url=record.url,
                score=round(coverage, 3),
            )
        )
    return out


def list_works(store: ContentStore, lang: str) -> list[ContentRecord]:
    return sorted(
        store.records("works", lang),
        key=lambda r: (r.order if r.order is not None else 10**6, r.date),
    )


def get_work(store: ContentStore, slug: str, lang: str) -> ContentRecord | None:
    return store.find("works", slug, lang)


def list_posts(store: ContentStore, lang: str) -> list[ContentRecord]:
    return sorted(store.records("posts", lang), key=lambda r: r.date, reverse=True)


def get_post(store: ContentStore, slug: str, lang: str) -> ContentRecord | None:
    return store.find("posts", slug, lang)


def list_library(store: ContentStore, lang: str) -> list[ContentRecord]:
    return sorted(store.records("library", lang), key=lambda r: r.date, reverse=True)


def get_library(store: ContentStore, slug: str, lang: str) -> ContentRecord | None:
    return store.find("library", slug, lang)
