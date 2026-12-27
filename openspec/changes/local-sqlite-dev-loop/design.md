# Design

## Context

动机见 proposal.md。约束：

- 生产的数据库与队列不变：PostgreSQL + procrastinate。SQLite 只出现在本地运行和测试里。
- 数据层、限流、预算、留言、迁移只有一份实现，不许复制出一个"SQLite 版业务代码"。
- 主 spec 库当前为空，`platform-runtime` 还在 `add-platform-api` 的 change 里；本 change 不动它。

读代码后确认的方言差异，一共五处：

```
 +---------------------+----------------------------+----------------------------+
 | 位置                 | PostgreSQL                 | SQLite                     |
 +---------------------+----------------------------+----------------------------+
 | db.get_engine       | pool_size / connect_timeout| 不认这些参数                |
 | limiter 的 upsert    | dialects.postgresql.insert | dialects.sqlite.insert     |
 | 自增主键             | BigInteger 可以自增         | 只有 INTEGER PRIMARY KEY   |
 | 迁移里的时间默认值    | now()                      | 只有 CURRENT_TIMESTAMP     |
 | worker 的调度        | procrastinate              | 无（PG 专有）               |
 +---------------------+----------------------------+----------------------------+
```

## Goals / Non-Goals

**Goals:**

- 本机不装 PostgreSQL，`uv run pytest` 把数据库相关的测试全部跑一遍。
- 本机不装 PostgreSQL，`docker compose up` 起得来 web 与 worker，`/healthz` 与 `/readyz` 都通过。
- 方言差异收在 `db.py` 和它的两个邻居里，业务代码不写 `if sqlite`。
- 生产那一条路的代码路径一行不改行为。

**Non-Goals:**

- 让 SQLite 成为受支持的 生产数据库。
- 给 SQLite 调度器做持久化、重试、多 worker 竞争。
- 改 procrastinate 的用法或版本。

## Decisions

### 1. 用协议头选方言，不加开关

`DATABASE_URL` 以 `sqlite` 开头就是 SQLite，否则按 PostgreSQL 处理。`db.py` 暴露一个 `is_sqlite()`，只有 `get_engine`、`limiter` 的 upsert 和 `worker` 的入口看它。

备选：加一个 `DB_BACKEND` 环境变量。否决：两份真相，可能互相矛盾，还要进 `.env.example` 和配置对照测试。

### 2. 自增主键用 `with_variant`，迁移改 `CURRENT_TIMESTAMP`

`UsageEvent.id` 和 `Inquiry.id` 写成 `BigInteger().with_variant(Integer, "sqlite")`。PostgreSQL 上仍是 `bigint`，SQLite 上变成 `integer primary key` 才会自增。

模型里的 `func.now()` 同样是 PostgreSQL 专有的，改为 `text("CURRENT_TIMESTAMP")`。

首批迁移里对应的五处一起改：两列 `id` 也用同一个 `with_variant`（模型的 variant 管不到 Alembic 建出来的表），`now()` 改为 `CURRENT_TIMESTAMP`，两种库都认。直接改这一份迁移而不是追加一份：它还没有在任何真实库上执行过（见 `add-platform-api` 的实施记录，未部署）。

### 3. SQLite 的引擎参数

`get_engine` 在 SQLite 下给 `connect_args={"timeout": 5}`，不传连接池大小（aiosqlite 走 `NullPool` 之外的默认池即可），建连后执行 `PRAGMA journal_mode=WAL` 和 `PRAGMA foreign_keys=ON`。WAL 让 web 读的时候 worker 还能写。

备选：`PRAGMA busy_timeout` 由 SQLAlchemy 的 `timeout` 参数代为设置，不再单独设。

### 4. worker：任务一份，调度器两个壳

把两个任务抽成 `worker/jobs.py` 里的普通函数 `refresh_content(store, http)` 和 `daily_cleanup()`。

```
                  python -m lumiq_api.worker
                             |
                      db.is_sqlite()?
                       /              \
                    yes                no
                     v                  v
          +------------------+   +---------------------------+
          | LoopScheduler    |   | procrastinate App          |
          | asyncio 循环      |   | @app.periodic + lock      |
          | 每个任务一把      |   | （现有代码，不动）           |
          | asyncio.Lock      |   +---------------------------+
          +------------------+                |
                     \                       /
                      \                     /
                       v                   v
                 jobs.refresh_content / jobs.daily_cleanup
```

LoopScheduler 的语义和 procrastinate 的 `periodic(cron=...)` + `lock` 对齐：

- 启动时每个任务先跑一次（procrastinate 的 worker 启动后会补上错过的周期；本地不需要精确，直接跑一次最直观）。
- 之后按固定间隔跑：刷新每 5 分钟；清理在每次循环里判断本地日期是否变了，变了就跑一次。
- 上一次没跑完，下一次直接跳过，和 `lock` 的行为一致。
- 任务抛异常只记日志，循环不停。

备选一：SQLite 下让 worker 进程打印一句"本地不需要 worker"然后退出。否决：刷新索引在本地也要跑，否则改了内容接口看不到变化，而且"跑通部署"要验证的就是两个进程都能起来。

备选二：用 APScheduler。否决：多一个依赖换来的 cron 解析，两个任务用不上。

### 5. `--apply-schema` 在 SQLite 下直接跳过

procrastinate 的表只在 PostgreSQL 下有意义。SQLite 下打印"SQLite 不需要队列的表"并以 0 退出，这样本地的一键脚本可以不判断后端，一条命令走到底。

### 6. 测试：默认 SQLite，PostgreSQL 靠环境变量

`conftest.py` 的 `db` 夹具：

- `TEST_DATABASE_URL` 没设：用 `tmp_path` 下的一个 SQLite 文件，`create_all` 建表，测试结束删文件。
- 设了且是 PostgreSQL：沿用现在的 `lumiq_test` schema 隔离。
- 设了且是 SQLite：同一个文件逻辑。

`test_db.py` 的 skip 标记去掉。`test_migration_creates_all_tables` 里查表名的 SQL 改为用 SQLAlchemy 的 `inspect()`，两种库都行；`alembic.ini` 不变，`env.py` 已经从 `DATABASE_URL` 读连接串，测试里照旧用 monkeypatch 指到临时文件。

新增 `tests/test_worker_loop.py`：用一个假的任务和一个假的时钟，断言"任务没跑完时下一次触发被跳过"和"任务抛异常后循环继续"。这条测试同时给 `add-platform-api` 的 8.6 补上"同一任务不并发"的专门测试。

### 7. compose：named volume

`compose.yaml` 加一个 `lumiq-data` 的 named volume，挂在 `/data`，`.env` 里 `DATABASE_URL=sqlite+aiosqlite:////data/lumiq.db`。不用 bind mount：Docker Desktop for Mac 的文件共享层上 SQLite 的文件锁不可靠。

web 和 worker 两个容器写同一个文件。SQLite 在 WAL 模式下多进程读写是安全的，前提是文件锁正常——named volume 在 Linux VM 内部，锁是真的。迁移在 web 启动前跑一次：compose 里给 web 加一个一次性的 `migrate` 服务，`web` 依赖它完成。

### 8. 本地一键路径

在仓库根目录加 `scripts/dev.sh`（`just` 或 `make` 都不引入，少一个工具）：

```
 pnpm build
      |
      v
 docker build -f apps/api/Dockerfile -t lumiq .
      |
      v
 docker compose up          migrate (一次性) --> web + worker
      |
      v
 curl 127.0.0.1:8000/healthz  /readyz
```

不带 Docker 的裸机方式也写进文档：`pnpm build` → `alembic upgrade head` → `uvicorn`，`DATABASE_URL` 指向仓库里被忽略的 `apps/api/.local/lumiq.db`。

## Risks / Trade-offs

- [本地跑的调度器不是生产那一个] → 生产侧的调度继续由 CI 里 PostgreSQL 那一遍覆盖；LoopScheduler 只做调度，任务函数两边共用。
- [SQLite 下 `DateTime(timezone=True)` 存的是不带时区的时间] → 这几列只用来排序和清理，不跨时区比较；`day` 列是 `Date`，两种库一致。
- [两个容器写同一个 SQLite 文件，偶尔 `database is locked`] → WAL + 5 秒 busy timeout；本地流量下几乎不会发生，发生了重试一次即可，不为此加队列。
- [`CURRENT_TIMESTAMP` 在 PostgreSQL 里返回的是事务开始时间，和 `now()` 等价] → 无行为差异。
- [改首批迁移] → 该迁移没有在任何真实库上跑过；上线后不再允许这样改。

## Migration Plan

纯本地与测试侧的变更，生产部署步骤不变。回滚就是还原这几个文件；SQLite 文件删掉即可。
