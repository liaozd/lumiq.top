# Tasks

## 1. 数据层接受 SQLite

- [x] 1.1 `pyproject.toml` 加 `aiosqlite`，`uv sync` 后 `uv run python -c "import aiosqlite"` 成功
- [x] 1.2 `db.py`：加 `is_sqlite()`，`get_engine` 按方言给连接参数（SQLite：`timeout`、WAL），验证：对 `sqlite+aiosqlite:///临时文件` 调 `ping()` 返回 True，`psycopg_conninfo()` 在 SQLite 下抛出明确的错误
- [x] 1.3 `models.py`：两个自增主键改 `BigInteger().with_variant(Integer, "sqlite")`，验证：SQLite 下连续插入三条 `UsageEvent`，id 为 1、2、3
- [x] 1.4 首批迁移的 `now()` 改 `CURRENT_TIMESTAMP`，验证：对空 SQLite 文件 `alembic upgrade head` 后三张表都在，`downgrade base` 后清空

## 2. 限流、预算、留言在 SQLite 下可用

- [x] 2.1 `budget/limiter.py` 的两处 upsert 按 `engine.dialect.name` 选 `insert` 模块，验证：现有 `test_db.py` 的全部用例在 SQLite 下通过
- [x] 2.2 `conftest.py` 的 `db` 夹具按方言分支，`TEST_DATABASE_URL` 没设时用 `tmp_path` 下的 SQLite 文件，验证：不设环境变量直接 `uv run pytest`，`test_db.py` 里没有被跳过的用例
- [x] 2.3 `test_db.py` 去掉 skip 标记，表名查询改用 `inspect()`，验证：`TEST_DATABASE_URL` 指向本机 PostgreSQL 时同一批用例也通过

## 3. worker 的 SQLite 调度器

- [x] 3.1 把两个任务抽到 `worker/jobs.py`，procrastinate 的壳改为调用它们，验证：`uv run ruff check .` 与 `uv run mypy src` 干净
- [x] 3.2 实现 `LoopScheduler`：启动先跑一次，刷新每 5 分钟，清理按本地日期变化触发，同一任务未完成时跳过，异常只记日志，验证：新增 `tests/test_worker_loop.py` 用假任务和假时钟覆盖"未完成时跳过"与"异常后继续"
- [x] 3.3 `worker/__main__.py` 与 `apply_schema` 按 `is_sqlite()` 分流，验证：`DATABASE_URL=sqlite+aiosqlite:///临时文件 uv run python -m lumiq_api.worker --apply-schema` 打印跳过并以 0 退出

## 4. 本地一键跑通

- [x] 4.1 `compose.yaml` 加 `lumiq-data` named volume 挂到 `/data`，加一次性的 `migrate` 服务，`web` 依赖它，验证：`docker compose config` 无报错
- [x] 4.2 `.env.example` 加注释掉的 SQLite 示例和 `STATIC_DIR` 说明，验证：`test_settings.py` 的对照测试通过
- [x] 4.3 写 `scripts/dev.sh`：构建前端 → 构建镜像 → `compose up`，等待后就绪后打印 `/healthz` 与 `/readyz`，验证：本机执行一次，两个端点都返回 200 且 `/readyz` 的数据库项为就绪
- [x] 4.4 在跑起来的本地服务上走一遍：首页、一个案例页、`/api/v1/content` 的 200 与 304、提交一条留言后 `uv run lumiq-api inquiries list --unread` 能看到，验证：结果记进本文件的实施记录

## 5. CI 与文档

- [x] 5.1 `.github/workflows/ci.yml` 的 `api` job 在 PostgreSQL 一遍之后，再用不设 `TEST_DATABASE_URL` 的环境跑一遍 `uv run pytest`，验证：工作流 YAML 能被 `actionlint` 或等价工具解析
- [x] 5.2 `AGENTS.md` 命令段加本地方式（SQLite 连接串、`scripts/dev.sh`、worker 在 SQLite 下的行为），`apps/api/README.md` 同步，验证：按文中命令逐条执行成功
- [x] 5.3 在 `add-platform-api/tasks.md` 里给 1.4 打勾并更新实施记录里"本机没有 docker"的说法，验证：`openspec status --change add-platform-api --json` 显示 1.4 完成

## 实施记录（2026-12-27）

已验证的：

- `uv run ruff check .`、`uv run mypy src` 干净。`uv run pytest` 不设 `TEST_DATABASE_URL` 时 73 个测试全部通过，没有跳过（改动前是 52 通过、15 跳过）。
- 同一套 73 个测试在一个一次性的 PostgreSQL 16 容器上也全部通过（`TEST_DATABASE_URL` 指过去），生产的数据层路径没有被改坏。
- worker 的生产路径（procrastinate）在同一个 PostgreSQL 容器上实跑：`--apply-schema` 写入了队列的表、第二次幂等跳过；worker 注册了 `refresh_content`（`*/5 * * * *`）和 `daily_cleanup`（`5 0 * * *`）并开始调度。
- SQLite 下：迁移建出三张表、`id` 自增为 `INTEGER`、`downgrade base` 清空；worker 启动打印调度器信息并执行首次刷新；`--apply-schema` 打印跳过并以 0 退出。
- `scripts/dev.sh` 在本机完整跑通，退出 0：镜像构建成功（含前端），`migrate` 一次性服务完成，`/healthz` 200，`/readyz` 200 且 `content_index`、`database` 都是 ok。8000 被另一个项目占用，自动用了 8001，重复运行端口稳定。
- 在跑起来的服务上走通过：首页 200、案例页 200、`/api/v1/works` 的 200（带 ETag）与 304、提交留言 202、在 web 容器里 `lumiq-api inquiries list --unread` 能看到、`lumiq-api usage` 有计数；从 worker 容器能读到同一条留言。
- `AGENTS.md` 和 `apps/api/README.md` 里的命令逐条执行过。

实施中发现、计划外的改动：

- **Dockerfile 有 bug**：Python 阶段在 `/repo` 下 `uv sync`，而 `uv.lock` 里项目根是 `.`（相对 `apps/api`），打出来的项目包里没有代码，容器里 import 不到 `lumiq_api`。改成在 `/repo/apps/api` 下 sync。这是 `add-platform-api` 的 1.4 一直没验证的那条，已在那边打勾。
- **迁移里的 `id` 列**：design 原本只说迁移里的 `now()` 要改，实际迁移里的两列 `id` 也要用 `with_variant`，否则 Alembic 建出来的表在 SQLite 下不自增（模型的 variant 管不到迁移）。design 的决定 2 已补上。
- **模型里的 `func.now()`**：和迁移是同一个问题，一并改成 `CURRENT_TIMESTAMP`。
- **迁移测试在 CI 上本来会失败**：Alembic 的 `env.py` 读 `DATABASE_URL`，而测试和 CI 只设了 `TEST_DATABASE_URL`。测试里把 `DATABASE_URL` 指到目标库。
- **`test_agent_api.py` 的 5 个测试也解开了跳过**：tasks 只写了 `test_db.py`，但 design 的目标是"数据库相关的测试全部跑一遍"。其中 `cast(usage_events as text)` 是 PostgreSQL 专有语法，改成用 ORM 取值。
- **compose 的端口做成可配置**，`migrate` 服务同时跑迁移和 `--apply-schema`（SQLite 下后者自动跳过），所以同一份 compose 两种库都能用，没有把 SQLite 写死进去。
- **worker 启动时配置了日志**并打印一行调度器信息，之前启动后一个字都不输出。
- `scripts/dev.sh` 不在宿主机先跑 `pnpm build`：Dockerfile 的第一阶段已经构建前端，design 的示意图里那一步是多余的。
- **配置文件拆成两份**（实施后、站长要求接入真实数据库时加的）：根目录 `.env` 是真实数据库，compose 通过 `LUMIQ_ENV_FILE`（默认 `.env`）读它；`.env.local` 是本地 SQLite，只有 `scripts/dev.sh` 用。占位符仍只有 `.env.example` 一份，没有再加根目录的。本地路径在拆分后重新用 `scripts/dev.sh` 跑通过。
- **访客地址改为明文保存**（站长要求，不再加盐哈希）：`hash_ip` 删除，两张表的 `ip_hash` 列改为 `client_ip`（`VARCHAR(45)`），新增迁移 `a1c3e5f7b9d1`，`IP_HASH_SALT` 配置项删除，`site-agent` spec 与 design 里"脱敏"的要求同步改掉。新增测试断言入库的是明文地址。真实库已通过 SSH 隧道升到这个版本。
- **定时任务改为嵌在 web 进程里**（站长要求，不想起两个容器）：新增 `EMBEDDED_WORKER`（默认开）。PostgreSQL 下嵌 procrastinate 的 worker（`install_signal_handlers=False`，文档给"作为 async task 跑在更大应用里"的用法），SQLite 下嵌循环调度器且启动时不再重复刷新。compose 的 `worker` 服务移到 `worker` profile 下，默认不启动；`scripts/dev.sh` 会清掉旧布局留下的 worker 容器。实跑验证：PG 下 `procrastinate_workers` 有心跳、周期任务入队并执行成功、SIGTERM 后记录消失；单容器下首页 / 案例页 / 内容接口 / 留言都正常，容器内存 132 MiB。另外补了根 logger 的配置，否则 uvicorn 下看不到定时任务的日志。
- **部署拓扑最终定型**（站长决定，推翻上一条"嵌在 web 进程里"作为生产的做法）：web 在远程服务器（`WEB_WORKERS=2`，`EMBEDDED_WORKER=false`），worker 在本地服务器单独一个容器，两者只通过数据库协调；`infra/ansible/` 用一条命令发布两处：本机构建一次镜像、rsync 到远程、远程起 `migrate` + `web`、本机起 `worker`。远程地址和数据库凭据只在被忽略的 `infra/ansible/deploy.ini` 这一个文件里（清单加变量，站长要求归一；根目录 `ansible.cfg` 指向它）。web 和 worker 都从外网连数据库，两台机器不在同一个网段。嵌入模式保留给本地单容器（`dev.sh` 写入 `EMBEDDED_WORKER=true`）。刷新频率改为 worker 启动时一次、之后每 `CONTENT_REFRESH_SECONDS`（默认 6 小时），这个配置项之前没人读。实测发现 uvicorn 多进程主进程会反复重拉失败的工作进程，所以镜像启动 uvicorn 之前先跑 `lumiq-api check-config`（它现在也检查配置矛盾）。远程是 Python 3.6，ansible-core 要用 2.17 以下的版本。

没有做或没有验证的：

- PostgreSQL 下的 compose（`docker compose up` 指向 PG）没有跑过，只验证了 SQLite 下的 compose 和 PG 下的裸机 worker。
- 裸机 uvicorn 的 `/readyz` 是 503：本机没有先跑 `pnpm build`，没有 `apps/web/out`，线上站点也还没部署，索引拉不到。容器里有静态产物，所以是 200。
- CI 没有推送到 GitHub，两遍 `pytest` 没有在 Actions 上跑过；只做了 YAML 解析和本地等价模拟（`TEST_DATABASE_URL=""`）。
- 走查留言的 CLI 是在容器里执行的（`docker compose exec web lumiq-api ...`），因为 SQLite 文件在 named volume 里，宿主机上的 `uv run lumiq-api` 看不到它。
- 两个容器写同一个 SQLite 文件时的并发压力没有专门测，只验证了共享和可见。

## Workflow follow-up

- 本 change 只改本地与测试侧，不需要 sync specs；归档前确认 `.openspec.yaml` 的 `skip_specs` 仍然成立。
- 归档后，如 `add-platform-api` 已归档，检查 `platform-runtime` 里 worker 的描述是否需要补一句"本地可用 SQLite 的进程内调度器"。
