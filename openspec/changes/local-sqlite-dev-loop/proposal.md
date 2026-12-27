# Proposal

## Why

`add-platform-api` 的代码已经落地，但"在本机跑通"这一步还断着：数据库相关的测试没有 `TEST_DATABASE_URL` 就整体跳过，本机没有 PostgreSQL 就等于没测；Dockerfile 和 compose 写好后没有构建和启动过；从构建到迁移到启动没有一条现成的路径可照着做。

站长的决定：生产保持 PostgreSQL + procrastinate 不变，SQLite 只用于本地运行和测试。

## What Changes

- `apps/api` 的数据层同时接受 PostgreSQL 和 SQLite 的连接串，按 `DATABASE_URL` 的协议头选择方言。业务代码（限流、预算、留言、迁移）不感知差异。
- worker 在 SQLite 下用一个进程内的定时循环代替 procrastinate。任务函数只有一份，两个调度器是壳。
- 数据库相关的测试默认跑在临时 SQLite 文件上，不再跳过；设了 `TEST_DATABASE_URL` 仍跑 PostgreSQL。
- 本地 compose 用 named volume 放 SQLite 文件；补一条本地一键路径：构建镜像 → 迁移 → 启动 web 与 worker。
- CI 的 `api` job 在 PostgreSQL 之后再跑一遍 SQLite。
- 文档补上本地方式：`AGENTS.md` 的命令段、`apps/api/README.md`、`.env.example` 的 SQLite 示例。

不做：改变生产的数据库或队列；让 SQLite 进入镜像的默认配置；向量检索；用 SQLite 跑 procrastinate。

## Capabilities

本 change 不改任何对外的行为要求：生产运行形态、接口、Agent 防线都和 `platform-runtime` 等 spec 一致，变的只是本地怎么跑和怎么测。因此不写 spec 增量，在 `.openspec.yaml` 里标记 `skip_specs`。

## Impact

- **代码**：`apps/api/src/lumiq_api/` 下的 `db.py`、`models.py`、`budget/limiter.py`、`worker/app.py`、`worker/__main__.py`；`pyproject.toml` 加 `aiosqlite`。
- **测试**：`tests/conftest.py` 的 `db` 夹具按方言分支；`tests/test_db.py` 的表名查询按方言分支；新增 SQLite 调度器的测试。
- **部署**：`compose.yaml` 加 volume；`Dockerfile` 不变。顺手关掉 `add-platform-api` 的任务 1.4（本机现在有 Docker）。
- **CI**：`.github/workflows/ci.yml` 的 `api` job 多一步。
- **已知风险**：Docker Desktop for Mac 上 SQLite 的文件锁在 bind mount 上不可靠，所以 compose 用 named volume；本地跑的调度器不是生产跑的那一个，生产侧仍由 PostgreSQL 的 CI 这一遍兜底。
