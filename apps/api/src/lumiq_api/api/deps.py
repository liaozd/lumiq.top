"""FastAPI 的依赖：应用状态里的共享对象。"""

from fastapi import Request

from ..settings import Settings, get_settings


def get_store(request: Request):
    return request.app.state.store


def settings() -> Settings:
    return get_settings()


def http_client(request: Request):
    return request.app.state.http
