# Proposal

## Why

前两个阶段交付的是一张静态的网：案例、文章、文库，都是给"人读"的。接下来要让它能被程序调用。接下来的方向是把能力做成接口和工具暴露出去，让外部的 Agent 也能调用。同时，公开内容需要有一个能回答问题的入口，而不是只有搜索。

另一个现实原因：联系页现在只有一个邮箱，访客的留言没有落点。

## What Changes

- 新建 `apps/api`：一个 FastAPI 服务，对外提供只读的内容接口、MCP 工具和站内问答 Agent。三者调用同一组服务函数。
- 接入外部 PostgreSQL，只存 git 放不了的状态：用量与预算、联系留言，以及可选的内容向量索引。内容本身仍在 git。
- 新增联系表单：留言入库，站长用命令行查看。
- 新增站内的问答入口页，调用 Agent 接口。
- 交付形态改变：镜像里的静态服务器换成这个 Python 进程，它同时托管静态文件和接口；定时任务由单独的 worker 进程执行，可以和 web 部署在不同主机上；两者用 Ansible 一起发布。外部 nginx 配置不变。
- 新增 Python 侧的工程链路：uv、ruff、pytest、Alembic 迁移、CI。

不做：对外 API 密钥与计费、Agent 登录与历史记录、任何写操作类工具、文库作为 Agent 的知识来源。

## Capabilities

### New Capabilities

- `content-api`：只读的内容接口，数据来自站点发布的公开索引。
- `mcp-tools`：MCP 服务端，把同一组内容能力注册为工具。
- `site-agent`：面向访客的问答 Agent，只读、带站内引用、可拒答、有预算。
- `contact-inquiries`：联系表单的提交、限流与站长的查看方式。
- `platform-runtime`：`apps/api` 的运行形态：进程、数据库、定时任务、配置与密钥、限流与健康检查、镜像组成。

### Modified Capabilities

（无新增修改。说明：本 change 落地后，第一阶段 `static-delivery` 里关于"镜像只含静态文件、没有服务进程"的两条要求不再成立。由于主 spec 库当前为空，无法在本 change 里写"修改"增量；待 `add-personal-site-phase-1` 归档后，需要补一个 change 把这两条标为移除，`platform-runtime` 接替。）

## Impact

- **代码**：新增 `apps/api` 整个目录；`apps/web` 增加联系表单与问答入口页；`packages/shared` 的索引记录类型被 Python 侧镜像为 Pydantic 模型。
- **依赖**：FastAPI、SQLAlchemy 2.0（async）、Alembic、psycopg 3、`mcp` Python SDK、LangGraph、Typer；一个 PG 承载的异步任务队列。
- **外部系统**：站长提供的 PostgreSQL（需要 DDL 权限用于迁移；pgvector 可用时启用向量检索）。LLM 与 embedding 由环境变量配置。
- **部署**：镜像从"静态服务器"变为"Python 进程 + worker"。`apps/web/nginx.conf` 删除；外部 nginx 的 upstream 不变。
- **风险面**：第一次出现公网可调用的 LLM 接口，预算与限流是本 change 的核心，不是附属。
