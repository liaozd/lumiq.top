# apps/api

`www.lumiq.top` 的平台服务：只读的内容接口、MCP 工具、站内问答 Agent、联系留言，以及托管在同一进程里的静态站点。

## 本地开发

```sh
cd apps/api
cp .env.example .env            # 填入真实值，.env 不进仓库
uv sync
uv run alembic upgrade head     # 业务表
uv run python -m lumiq_api.worker --apply-schema   # 定时任务队列的表，只需一次
uv run uvicorn lumiq_api.main:app --reload --port 8000
```

检查：

```sh
uv run ruff check .
uv run mypy src
uv run pytest                    # 设置了 TEST_DATABASE_URL 时会多跑数据库相关的测试
```

## 两个进程

同一个镜像，两个进程：

| 进程 | 命令 | 作用 |
|---|---|---|
| web | `uvicorn lumiq_api.main:app` | 静态页面、`/api/v1`、`/mcp`、`/healthz`、`/readyz` |
| worker | `python -m lumiq_api.worker` | 每 5 分钟刷新索引、每天清理过期用量 |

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

部署与外部 nginx 见 [infra/nginx/README.md](../../infra/nginx/README.md)。
