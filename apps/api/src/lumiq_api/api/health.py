"""存活与就绪分开：存活只表示进程在，就绪报告索引、数据库、模型配置各自的状态。"""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from .. import db
from ..agent.llm import model_ready
from ..settings import get_settings

router = APIRouter()


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
async def readyz(request: Request) -> JSONResponse:
    s = get_settings()
    checks = {
        "content_index": "ok" if request.app.state.store.loaded else "not_ready",
        "database": "ok" if await db.ping() else "not_ready",
        "model": "ok" if model_ready() else ("disabled" if not s.enable_agent else "not_ready"),
    }
    ready = all(v in {"ok", "disabled"} for v in checks.values())
    return JSONResponse(status_code=200 if ready else 503, content={"checks": checks})
