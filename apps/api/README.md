# apps/api

`www.lumiq.top` 的平台服务：只读的内容接口、MCP 工具、站内问答 Agent、联系留言，以及托管在同一进程里的静态站点。

## 本地开发

本地用 SQLite，不需要装 PostgreSQL。生产仍是 PostgreSQL，由 `DATABASE_URL` 的协议头决定走哪一种。

整站跑在一个容器里（构建镜像、迁移、起 web，定时任务在 web 进程内，等就绪后打印健康检查）：

```sh
scripts/dev.sh                   # 在仓库根目录。用 SQLite，配置在它生成的 .env.local 里
docker compose down              # 停止；加 -v 连 SQLite 文件一起删
```

配置分两份，都已被 git 忽略：根目录 `.env` 是真实数据库，compose 默认读它（部署见 [infra/ansible/README.md](../../infra/ansible/README.md)；占位符和全部配置项的说明在 `.env.example`）；`.env.local` 是本地 SQLite，只有 `scripts/dev.sh` 用。

不开 Docker，只起服务：

```sh
cd apps/api
export DATABASE_URL=sqlite+aiosqlite:///$(pwd)/.local/lumiq.db   # 目录不存在就先建
uv sync
uv run alembic upgrade head      # 业务表
uv run python -m lumiq_api.worker --apply-schema   # SQLite 下会打印"跳过"，可以不跑
pnpm --filter @lumiq/web build   # 在仓库根目录；服务从 apps/web/out 读页面和索引
uv run uvicorn lumiq_api.main:app --reload --port 8000
```

SQLite 下定时任务不走队列，由进程内的循环调度：启动先刷新一次，之后每 `CONTENT_REFRESH_SECONDS`（默认 6 小时）刷新，本地日期变化时清理过期用量。

检查：

```sh
uv run ruff check .
uv run mypy src
uv run pytest                    # 数据库相关的测试跑在临时 SQLite 上
TEST_DATABASE_URL=postgresql+psycopg://... uv run pytest   # 换成 PostgreSQL 再跑一遍，CI 两种都跑
```

## 进程

生产是分开部署的两个进程，同一个镜像：

| 进程 | 命令 | 作用 |
|---|---|---|
| web | `uvicorn lumiq_api.main:app --workers N` | 静态页面、`/api/v1`、`/mcp`、`/healthz`、`/readyz`；N 由 `WEB_WORKERS` 定，每个进程约 130 MB |
| worker | `python -m lumiq_api.worker` | 刷新索引（启动时一次，之后每 6 小时）、每天清理过期用量 |

镜像启动 uvicorn 之前先跑 `lumiq-api check-config`：配置矛盾就直接退出，不让 uvicorn 的主进程反复重拉失败的工作进程。

定时任务也可以嵌在 web 进程里（`EMBEDDED_WORKER=true`），本地单容器就是这么跑的；这时 `WEB_WORKERS` 必须是 1，否则每个进程里都会跑一份定时任务。部署用 Ansible，见 [infra/ansible/README.md](../../infra/ansible/README.md)；手动用 compose 拆开时：`docker compose --profile worker up -d worker`。

## 接口

| 路径 | 说明 |
|---|---|
| `GET /healthz` `/readyz` | 存活、就绪（索引 / 数据库 / 模型） |
| `GET /api/v1/works` `/works/{slug}` | 作品，`?lang=zh|en`，列表不带正文 |
| `GET /api/v1/posts` `/posts/{slug}` | 文章 |
| `GET /api/v1/library` `/library/{slug}` | 文库 |
| `GET /api/v1/search?q=` | 词法检索 |
| `GET /api/v1/recommend?brief=` | 按需求描述推荐案例 |
| `POST /api/v1/inquiries` | 联系留言 |
| `POST /api/v1/agent/chat` | 问答，SSE 返回阶段和回答；需要 `ENABLE_AGENT` |
| `POST /mcp` | MCP，五个只读工具；需要 `ENABLE_MCP` |

内容接口支持 `ETag` / `304`，没有写方法。所有接口都按客户端地址限流，没有配置数据库时返回未就绪而不是放行。

## 命令行

```sh
uv run lumiq-api                # 等价于 python -m lumiq_api.cli
```

- `inquiries list [--unread]`、`show <id>`、`read <id>`、`archive <id>`：看和处理留言
- `usage`：当日各功能的次数与 token，不含任何对话文本
- `check-config`：按已打开的功能列出缺少的环境变量

## 边界

- 内容在 git，状态在数据库。服务只读站点发布的 `/content/*.json`，数据库里没有任何内容正文。
- `content/services.py` 是唯一的内容实现，REST、MCP、Agent 都只调它。
- Agent 只检索作品和文章，文库不进上下文；回答里的站内链接必须来自检索结果，否则整段替换。
- 三类硬限制都在调用模型之前判断：每地址每日次数、全站每日 token、单次输出上限。

部署见 [infra/ansible/README.md](../../infra/ansible/README.md)，外部 nginx 见 [infra/nginx/README.md](../../infra/nginx/README.md)。
