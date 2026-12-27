"""应用入口：路由、MCP、静态文件。静态挂载放在所有 API 路由之后。"""

import logging
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from starlette.routing import Route

from . import db
from .api import agent, content, health, inquiries
from .content.store import ContentStore
from .mcp.server import build_mcp
from .settings import Settings, get_settings
from .worker.app import EmbeddedWorker

DEFAULT_STATIC_DIR = Path(__file__).resolve().parents[2] / "web" / "out"


def _not_enabled() -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": "这个功能没有打开"})


class _McpDispatcher:
    """把请求交给 MCP 子应用。

    挂载后子应用拿到的路径是 `/mcp/` 且 root_path 是 `/mcp`；直接请求 `/mcp` 时这两样都要补上，
    这样标准的 MCP 地址和带斜杠的地址都能用，不需要先吃一个 307。
    用类而不是函数：Starlette 只把"非函数"的可调用对象当成 ASGI 应用。
    """

    def __init__(self, mcp_app, mount_path: str) -> None:
        self._app = mcp_app
        self._mount_path = mount_path

    async def __call__(self, scope, receive, send) -> None:
        if scope["path"] == self._mount_path:
            scope = {
                **scope,
                "path": f"{scope['path']}/",
                "root_path": scope.get("root_path", "") + scope["path"],
            }
        await self._app(scope, receive, send)


def build_mcp_app(store: ContentStore, s: Settings):
    """构建 MCP 服务和它的 ASGI 应用。

    子应用挂在 /mcp 下，所以它自己的路径是 /。MCP 自带 DNS 重绑定防护，
    会校验 Host 头，允许的域名来自配置。
    """
    hosts = [h.strip() for h in s.mcp_allowed_hosts.split(",") if h.strip()]
    security = TransportSecuritySettings(
        allowed_hosts=hosts,
        allowed_origins=[s.site_origin.rstrip("/")]
        + [f"http://{h}" for h in hosts if "*" not in h],
    )
    mcp = build_mcp(store)
    # 无状态、每个请求直接返回 JSON：最适合被外部 Agent 反复调用，服务端不保存会话
    app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        transport_security=security,
    )
    return mcp, app


def _configure_logging() -> None:
    """uvicorn 只配自己的 logger，定时任务（procrastinate）的 INFO 会被丢掉。

    根 logger 还没有 handler 时补一个，这样"worker 已启动 / 已停止"在容器日志里看得到。
    """
    root = logging.getLogger()
    if not root.handlers:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(name)s: %(message)s")
    root.setLevel(logging.INFO)


def create_app() -> FastAPI:
    _configure_logging()
    s = get_settings()
    s.assert_startup()
    static_dir = Path(s.static_dir) if s.static_dir else DEFAULT_STATIC_DIR
    store = ContentStore()
    mcp, mcp_app = build_mcp_app(store, s) if s.enable_mcp else (None, None)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 数据库和模型的可用性在 /readyz 里报告，缺了不阻止启动：站点照样能看
        app.state.http = httpx.AsyncClient(timeout=10)
        await store.refresh(
            s.site_origin, str(static_dir) if static_dir.is_dir() else None, app.state.http
        )
        # 定时任务在同一个进程里跑；没有数据库时它什么都不做
        worker = EmbeddedWorker(store, app.state.http) if s.embedded_worker else None
        if worker is not None:
            worker.start()
        try:
            async with AsyncExitStack() as stack:
                if mcp is not None:
                    # MCP 的会话管理器要在我们的生命周期里启动，挂载本身不会替我们做这件事
                    await stack.enter_async_context(mcp.session_manager.run())
                yield
        finally:
            # 先停定时任务，再关它还在用的连接
            if worker is not None:
                await worker.stop()
            await app.state.http.aclose()
            await db.dispose()

    api = FastAPI(title="lumiq platform", lifespan=lifespan, docs_url=None, redoc_url=None)
    api.state.store = store

    api.include_router(health.router)
    api.include_router(content.router)
    api.include_router(inquiries.router)
    if s.enable_agent:
        api.include_router(agent.router)
    else:
        # 没打开的功能明确返回 404，不让请求落到后面的静态文件挂载上变成 405
        api.add_api_route("/api/v1/agent/chat", _not_enabled, methods=["POST"])

    if mcp is not None:
        dispatcher = _McpDispatcher(mcp_app, "/mcp")
        api.router.routes.append(
            Route("/mcp", dispatcher, methods=["GET", "POST", "DELETE"], include_in_schema=False)
        )
        api.mount("/mcp", dispatcher)
    else:
        api.add_api_route("/mcp", _not_enabled, methods=["GET", "POST", "DELETE"])

    # 静态文件最后挂载：它接住所有没有被上面接走的路径
    if static_dir.is_dir():
        api.mount("/", StaticFiles(directory=str(static_dir), html=True), name="site")
    return api


app = create_app()
