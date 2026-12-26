"""已发布内容的记录结构，镜像 packages/shared 里的 contentRecord。"""

from typing import Literal

from pydantic import BaseModel, Field

Lang = Literal["zh", "en"]
ItemType = Literal["works", "posts", "library"]
RecordType = Literal["work", "post", "library"]

SITE_ORIGIN = "https://www.lumiq.top"


class ContentRecord(BaseModel):
    slug: str
    type: RecordType
    lang: Lang
    title: str
    summary: str = ""
    date: str
    updated: str | None = None
    body: str = ""
    url: str
    # 作品
    role: str | None = None
    stack: list[str] | None = None
    results: list[str] | None = None
    status: Literal["live", "archived", "demo"] | None = None
    download: str | None = None
    featured: bool | None = None
    order: int | None = None
    # 文库
    author: str | None = None
    source_url: str | None = Field(default=None, alias="sourceUrl")
    topics: list[str] | None = None

    model_config = {"populate_by_name": True}


class SearchHit(BaseModel):
    """对外输出的一条内容。默认不带正文，正文只在按 slug 读取时返回。"""

    slug: str
    type: RecordType
    lang: Lang
    title: str
    summary: str
    url: str


class Recommendation(BaseModel):
    slug: str
    title: str
    summary: str
    url: str
    score: float
