"""
已发布内容的读取与缓存。
服务不读仓库，只读站点对外发布的 /content/{works,posts,library}.json：
同目录下有静态产物时读本地文件（单体镜像里它和镜像一起发布），否则走 HTTP。
刷新失败时保留旧数据。
"""

import asyncio
import hashlib
import json
from pathlib import Path

import httpx

from .schema import ContentRecord, ItemType

FILES: dict[ItemType, str] = {
    "works": "works.json",
    "posts": "posts.json",
    "library": "library.json",
}


def _parse(items: list[dict]) -> list[ContentRecord]:
    return [ContentRecord.model_validate(item) for item in items]


class ContentStore:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._records: dict[ItemType, list[ContentRecord]] = {
            "works": [],
            "posts": [],
            "library": [],
        }
        self._version: str | None = None
        self.loaded = False

    @classmethod
    def from_records(cls, records: dict[str, list[ContentRecord]]) -> "ContentStore":
        store = cls()
        for key, value in records.items():
            store._records[key] = list(value)  # type: ignore[index]
        store.loaded = True
        store._version = hashlib.sha1(
            json.dumps(
                {k: [r.model_dump() for r in v] for k, v in store._records.items()},
                sort_keys=True,
                ensure_ascii=False,
            ).encode()
        ).hexdigest()[:16]
        return store

    @property
    def version(self) -> str:
        return self._version or "empty"

    def records(self, item_type: ItemType, lang: str) -> list[ContentRecord]:
        return [r for r in self._records[item_type] if r.lang == lang]

    def all(self) -> list[ContentRecord]:
        return [r for items in self._records.values() for r in items]

    def find(self, item_type: ItemType, slug: str, lang: str) -> ContentRecord | None:
        return next((r for r in self.records(item_type, lang) if r.slug == slug), None)

    async def refresh(self, origin: str, static_dir: str | None, client: httpx.AsyncClient) -> bool:
        """拉取最新索引。成功返回 True；任何失败都保留旧数据并返回 False。"""
        async with self._lock:
            try:
                fetched = await self._load(origin, static_dir, client)
            except Exception:
                return False
            self._records = fetched
            self.loaded = True
            self._version = hashlib.sha1(
                json.dumps(
                    {k: [r.model_dump() for r in v] for k, v in fetched.items()},
                    sort_keys=True,
                    ensure_ascii=False,
                ).encode()
            ).hexdigest()[:16]
            return True

    async def _load(
        self, origin: str, static_dir: str | None, client: httpx.AsyncClient
    ) -> dict[ItemType, list[ContentRecord]]:
        result: dict[ItemType, list[ContentRecord]] = {}
        local = Path(static_dir) / "content" if static_dir else None
        for item_type, name in FILES.items():
            raw: str | None = None
            if local is not None and (local / name).is_file():
                raw = (local / name).read_text(encoding="utf-8")
            else:
                response = await client.get(f"{origin.rstrip('/')}/content/{name}")
                if response.status_code != 200:
                    raise RuntimeError(f"索引 {name} 返回 {response.status_code}")
                raw = response.text
            result[item_type] = _parse(json.loads(raw))
        return result
