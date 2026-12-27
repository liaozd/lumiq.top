# syntax=docker/dockerfile:1
# 一个镜像，两种进程（web 与 worker），在仓库根目录构建：
#   docker build -f apps/api/Dockerfile -t lumiq .
# 阶段 1 构建静态导出，阶段 2 是 Python 运行时。运行时没有 Node、构建工具链和前端源码。

# ---------- 阶段 1：静态导出 ----------
FROM node:22-alpine AS web
WORKDIR /repo
RUN corepack enable
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared/package.json packages/shared/
RUN pnpm install --frozen-lockfile
COPY . .
# 问答页依赖内容服务，确认上线后再打开
ARG ENABLE_ASK=0
ENV NEXT_PUBLIC_ENABLE_ASK=${ENABLE_ASK}
RUN pnpm --filter @lumiq/web build

# ---------- 阶段 2：Python 运行时 ----------
FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
# 工作目录是 apps/api：uv.lock 里项目根记的是 "."，在别处 sync 会打出一个没有代码的空包
WORKDIR /repo/apps/api
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH \
    STATIC_DIR=/app/out
COPY apps/api/pyproject.toml apps/api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY apps/api ./
RUN uv sync --frozen --no-dev && rm -rf tests
COPY --from=web /repo/apps/web/out /app/out
# 回到仓库根，和 alembic.ini 的相对路径无关的命令都从这里跑；alembic 要在 apps/api 下执行
WORKDIR /repo
EXPOSE 8000
# 标签用来识别和清理本项目的旧镜像
LABEL org.opencontainers.image.title=lumiq
# 不给 uvicorn 开 --proxy-headers：是否信任转发头由应用里的 TRUST_PROXY 决定。
# WEB_WORKERS 是 uvicorn 的进程数。先用 check-config 预检：配置有问题就直接退出，
# 不让 uvicorn 的主进程反复重拉失败的工作进程。exec 让停止信号直达 uvicorn
CMD ["sh", "-c", "lumiq-api check-config && exec uvicorn lumiq_api.main:app --host 0.0.0.0 --port 8000 --workers ${WEB_WORKERS:-1}"]
