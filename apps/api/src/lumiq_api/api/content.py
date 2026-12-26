"""只读的内容接口。数据来自已发布的索引；索引未就绪时返回 503，不返回空结果。"""

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.responses import JSONResponse

from ..budget.limiter import check_and_consume
from ..content import services
from ..content.schema import ContentRecord, ItemType, Lang, Recommendation
from ..http.client import client_ip, hash_ip
from ..settings import get_settings
from .deps import get_store

router = APIRouter(prefix="/api/v1")


def _not_ready() -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "内容索引尚未就绪，请稍后重试。"})


def _etag(request: Request) -> str:
    return f'"{request.app.state.store.version}"'


def _maybe_304(request: Request, if_none_match: str | None) -> Response | None:
    etag = _etag(request)
    if if_none_match and etag in [t.strip() for t in if_none_match.split(",")]:
        return Response(status_code=304, headers={"ETag": etag})
    return None


def _headers(request: Request) -> dict[str, str]:
    return {"ETag": _etag(request), "Cache-Control": "public, max-age=60"}


async def _rate_limit(request: Request) -> Response | None:
    """内容接口只有频率限制。没有数据库时不放行也不拒绝，按就绪状态处理。"""
    s = get_settings()
    if not s.database_url:
        return None
    ip_hash = hash_ip(client_ip(request, s.trust_proxy), s.ip_hash_salt)
    if not await check_and_consume("api", ip_hash or "anon", s.content_requests_per_ip_per_minute):
        return JSONResponse(status_code=429, content={"detail": "请求过于频繁。"})
    return None


def _out(record: ContentRecord, with_body: bool) -> dict:
    data = record.model_dump(by_alias=True)
    if not with_body:
        data.pop("body", None)
    return data


@router.get("/works")
async def works(
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    if not _store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    if cached := _maybe_304(request, if_none_match):
        return cached
    return JSONResponse(
        [_out(r, False) for r in services.list_works(_store, lang)], headers=_headers(request)
    )


@router.get("/works/{slug}")
async def work(
    slug: str,
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    return await _detail(request, _store, "works", slug, lang, if_none_match)


@router.get("/posts")
async def posts(
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    if not _store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    if cached := _maybe_304(request, if_none_match):
        return cached
    return JSONResponse(
        [_out(r, False) for r in services.list_posts(_store, lang)], headers=_headers(request)
    )


@router.get("/posts/{slug}")
async def post(
    slug: str,
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    return await _detail(request, _store, "posts", slug, lang, if_none_match)


@router.get("/library")
async def library(
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    if not _store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    if cached := _maybe_304(request, if_none_match):
        return cached
    return JSONResponse(
        [_out(r, False) for r in services.list_library(_store, lang)], headers=_headers(request)
    )


@router.get("/library/{slug}")
async def library_entry(
    slug: str,
    request: Request,
    lang: Lang = "zh",
    if_none_match: str | None = Header(default=None),
    _store=Depends(get_store),
) -> Response:
    return await _detail(request, _store, "library", slug, lang, if_none_match)


@router.get("/search")
async def search(
    request: Request,
    q: str = Query(min_length=1, max_length=200),
    lang: Lang = "zh",
    type: ItemType | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    _store=Depends(get_store),
) -> Response:
    if not _store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    hits = services.search_content(_store, q, lang, (type,) if type else None, limit=limit)
    return JSONResponse([h.model_dump() for h in hits], headers=_headers(request))


@router.get("/recommend")
async def recommend(
    request: Request,
    brief: str = Query(min_length=1, max_length=1000),
    lang: Lang = "zh",
    limit: int = Query(default=3, ge=1, le=10),
    _store=Depends(get_store),
) -> Response:
    if not _store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    items: list[Recommendation] = services.recommend_works(_store, brief, lang, limit=limit)
    return JSONResponse([r.model_dump() for r in items], headers=_headers(request))


async def _detail(
    request: Request, store, item_type: ItemType, slug: str, lang: Lang, if_none_match: str | None
) -> Response:
    if not store.loaded:
        return _not_ready()
    if limited := await _rate_limit(request):
        return limited
    record = store.find(item_type, slug, lang)
    if record is None:
        return JSONResponse(
            status_code=404,
            content={"detail": f"没有 lang={lang} 的 {item_type}/{slug}"},
        )
    if cached := _maybe_304(request, if_none_match):
        return cached
    return JSONResponse(_out(record, True), headers=_headers(request))
