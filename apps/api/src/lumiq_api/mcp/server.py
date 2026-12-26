"""MCP 服务端：五个只读工具，全部调 content/services.py，不另写查询逻辑。"""

from typing import Any

from mcp.server.mcpserver import MCPServer

from ..content import services
from ..content.schema import ItemType, Lang
from ..content.store import ContentStore

MAX_RESULTS = 10


def build_mcp(store: ContentStore) -> MCPServer:
    mcp = MCPServer("lumiq")

    @mcp.tool()
    def search_content(
        query: str, lang: Lang = "zh", type: str | None = None
    ) -> list[dict[str, Any]]:
        """搜索站内已发布的作品、文章和文库。query 是关键词；type 可选 works / posts / library。"""
        types: tuple[ItemType, ...] | None = (type,) if type else None  # type: ignore[assignment]
        return [
            h.model_dump()
            for h in services.search_content(store, query, lang, types, limit=MAX_RESULTS)
        ]

    @mcp.tool()
    def get_work(slug: str, lang: Lang = "zh") -> dict[str, Any] | None:
        """按 slug 读取一个作品案例，返回完整记录（含正文和规范 URL）。"""
        record = services.get_work(store, slug, lang)
        return record.model_dump(by_alias=True) if record else None

    @mcp.tool()
    def list_posts(lang: Lang = "zh") -> list[dict[str, Any]]:
        """列出全部文章，按发布日期倒序。"""
        return [r.model_dump(by_alias=True) for r in services.list_posts(store, lang)]

    @mcp.tool()
    def get_post(slug: str, lang: Lang = "zh") -> dict[str, Any] | None:
        """按 slug 读取一篇文章，返回完整记录（含正文和规范 URL）。"""
        record = services.get_post(store, slug, lang)
        return record.model_dump(by_alias=True) if record else None

    @mcp.tool()
    def recommend_works(brief: str, lang: Lang = "zh", limit: int = 3) -> list[dict[str, Any]]:
        """按一段需求描述推荐匹配的案例。返回按匹配度排序的列表，每项带规范 URL。"""
        return [
            r.model_dump()
            for r in services.recommend_works(store, brief, lang, limit=min(limit, MAX_RESULTS))
        ]

    return mcp
