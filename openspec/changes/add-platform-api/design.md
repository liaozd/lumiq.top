# Design

## Context

动机见 proposal.md。前两个阶段定下的边界在这里第一次受到真正的考验：

- `content/` 是唯一来源，构建产出 `/content/*.json`。
- `apps/web` 没有服务端逻辑。
- 服务端能力只有一个实现。

站长的既定决定：FastAPI 而不是 Django（愿意放弃 ORM 和 admin）；单体 Docker 部署；前面的 nginx 在腾讯云侧管理，不在本仓库；仓库公开；有 Celery 类的定时任务；外部 PostgreSQL 由站长提供。

## Goals / Non-Goals

**Goals:**

- 一组服务函数，三个门面：REST、MCP、Agent 都调它。
- Agent 的每一道防线都是代码，不是提示词。
- 数据库只放状态，随时可以清空重建派生数据。
- 不配置数据库和模型密钥时，站点照样能看。

**Non-Goals:**

- 对外 API 密钥、计费、钱包。
- 登录、对话历史、个性化。
- 文库作为 Agent 的知识来源。
- 后台管理界面。

## Decisions

### 1. 为什么是 FastAPI

三个门面都是 I/O 密集且需要流式输出，MCP 官方 SDK 对 FastAPI 是一等支持，LangGraph 原生异步。Django 的 admin 在这里没有用武之地：需要管理的只有留言和预算，命令行足够。代价是鉴权、项目结构和迁移要自己搭，以及 ORM 的异步写法比 Django 多一些样板。

### 2. 目录

```
apps/api/
  pyproject.toml            # uv
  Dockerfile
  .env.example
  alembic/                  # 迁移
  src/lumiq_api/
    main.py                 # 应用入口：路由、MCP 挂载、静态文件
    settings.py             # pydantic-settings，只读环境变量
    db.py                   # async engine 与 session
    models/                 # SQLAlchemy 2.0 Mapped 模型
    schemas/                # Pydantic，镜像 packages/shared 的索引记录
    content/                # 读取已发布索引、缓存与刷新
      services.py           # <-- 唯一的实现：搜索 / 读取 / 推荐
    api/                    # REST 路由，调 services
    mcp/                    # MCP 工具，调 services
    agent/                  # LangGraph 图，节点调 services
    inquiries/              # 留言
    budget/                 # 限流与预算
    worker/                 # 定时任务
    cli.py                  # Typer：留言、用量、同步
```

规则：`api/`、`mcp/`、`agent/` 都不许直接碰 `content/` 的数据结构，只能调 `content/services.py`。

### 3. 数据来源：读站点发布的索引，不读仓库

服务启动和定时任务时拉取站点自己托管的 `/content/works.json` 等文件，解析成内存里的记录，带 ETag。这样做的好处是服务与仓库解耦，"构建出来的就是公开集合"这条规则在服务端也成立。刷新间隔默认 5 分钟，由环境变量配置。

### 4. 检索：词法在进程内，向量可选

内容量在几百篇以内，词法检索直接在内存里做，和第二阶段的搜索用同一套切分规则（CJK 二元加英文按词）。向量检索是增强项：当数据库有 pgvector 扩展且配置了 embedding 模型时启用，同步任务为每条内容算向量存入；两者都不可用时，Agent 退化为纯词法检索，功能不断。

不依赖数据库的全文检索扩展，因为托管 PostgreSQL 能否装中文分词扩展未知。

### 5. Agent 的图

```
  提问 --> 范围判断 --超出范围--> 拒答
               |
               v
          检索（services）--> 组织上下文 --> 模型作答（流式）
               |
               v
          引用校验：回答里的站内链接是否都在检索结果里
               |-- 不在 --> 替换为保守回答
               v
             输出
```

- **范围判断**用模型做，但拒答文案是固定的。
- **引用校验**在服务端完成后才把整段回答发给访客。这意味着不能逐 token 流式输出，只能"先显示状态、再一次性显示回答"。接受这个代价：一个带假链接的流式回答比等两秒钟更伤信任。
- **上下文**只放检索出来的片段，每条带规范 URL，要求模型引用时只能用这些地址。
- **成本**在每个节点上设请求次数和 token 上限；上下文按模块压缩。

### 6. 三类硬限制

| 限制 | 默认值 | 存储位置 |
|---|---|---|
| 每个客户端地址每日 Agent 请求 | 20 次 | PostgreSQL，按日分区键 |
| 全站每日 token 总量 | 1,000,000 | PostgreSQL |
| 单次回答最大输出 | 1000 token | 传给模型的参数 |

客户端地址直接明文保存（2026-12-27 站长决定去掉原先的加盐哈希）。触顶时的文案固定，不调用模型。

MCP 和内容接口只有频率限制，没有 token 预算，因为它们不调用模型。

### 7. 联系表单

静态页上的表单直接提交到同源的 `/api/v1/inquiries`。三道防垃圾：诱饵字段、每地址每小时 5 次、邮箱格式校验。留言只进数据库，站长用 `lumiq-cli inquiries list` 查看。不做邮件通知，留作后续。

### 8. 运行形态与镜像

```
  阶段 1  node: 构建静态导出            -->  out/
  阶段 2  python (uv): 装 apps/api, 拷入 out/
  运行时  web    uvicorn: / 静态文件 (最后挂载) | /api/v1 | /mcp | /healthz /readyz
          worker 定时任务
```

- 同一镜像、两处部署（2026-12-27 站长最终决定）：web 在远程服务器（uvicorn `--workers 2`，`EMBEDDED_WORKER=false`），worker 在本地服务器上单独一个容器，两者只通过数据库协调。镜像在本地构建一次再传到远程，远程不跑前端构建；用 Ansible 一条命令发布两处，见 `infra/ansible/`。定时任务嵌在 web 进程里的模式（procrastinate `install_signal_handlers=False`）保留给本地单容器，这时 `WEB_WORKERS` 必须是 1。镜像启动 uvicorn 之前先跑 `lumiq-api check-config`：实测 uvicorn 的多进程主进程会反复重拉失败的工作进程，配置错误时容器看着活着其实不服务。
- 静态文件由 Starlette 的 `StaticFiles` 托管，`trailingSlash: true` 的目录结构正好匹配；不带斜杠的请求由它重定向，重定向是相对地址。
- 第一阶段的 `apps/web/nginx.conf` 删除。外部 nginx 的 upstream 不变，但必须按 `infra/nginx/README.md` 关闭 `/mcp` 和 Agent 路径的缓冲。
- 迁移在部署时由一条命令执行，不放在容器启动脚本里自动跑，避免多副本重复迁移。

### 9. 配置

| 变量 | 用途 | 缺失时 |
|---|---|---|
| `DATABASE_URL` | PostgreSQL，支持 `sslmode` | 依赖数据库的功能未就绪，站点可看 |
| `LLM_API_KEY` / `LLM_MODEL` / `LLM_BASE_URL` | 模型 | Agent 未就绪 |
| `EMBEDDING_API_KEY` / `EMBEDDING_MODEL` | 向量（可选） | 退化为词法检索 |
| `SITE_ORIGIN` | 拉取索引的地址 | 用默认值 |
| `TRUST_PROXY` | 是否信任转发头 | 默认关闭 |
| `AGENT_*` / `RATE_*` | 各项上限 | 用默认值 |

### 10. 定时任务

用 PostgreSQL 承载的异步队列（procrastinate 或 PgQueuer，搭骨架时二选一），不引入 Redis。三个任务：刷新索引（worker 启动时一次，之后每 `CONTENT_REFRESH_SECONDS`，默认 6 小时）、重置每日计数（每日零点）、清理 30 天前的用量记录（每日）。队列自带锁，保证同一任务不并发。

## Risks / Trade-offs

- [第一次出现公网可调用的 LLM 接口，可能被刷] → 三类硬限制都在调模型之前判断；预算计数先扣后用；触顶文案不调模型；默认值偏保守，可在环境变量里放宽。
- [引用校验让 Agent 不能逐 token 流式] → 接受，见 Decisions 第 5 条。
- [托管 PostgreSQL 没有 pgvector] → 向量检索是可选项，退化路径已定。
- [外部 nginx 未关闭缓冲，流式与 MCP 会被截断或攒包] → 文档已写明；上线时联调验证，作为 tasks 里的一项。
- [转发头被伪造导致限流被绕过] → 默认不信任转发头；只有确认在可信代理后面时才开启。
- [contact 表单成为垃圾入口] → 诱饵加频率限制；留言不公开展示，最坏情况只是数据库里多几行。
- [个人备案下提供公开生成式 AI 服务的合规要求] → 站长已决定暂不作为设计条件，此处只记录。
- [迁移与多进程启动顺序] → 迁移独立执行；服务在表不存在时把相关功能标为未就绪而不是崩溃。

## Migration Plan

1. 先上线只带内容接口和静态托管的版本，Agent 与 MCP 路由暂不开放（环境变量开关）。
2. 接入数据库，跑迁移，开放联系表单。
3. 配置模型密钥，小范围自己试用 Agent，核对用量记录。
4. 开放 MCP。
5. 回滚：重新部署第一阶段的镜像标签即可，静态内容不受影响。

## 实施后的修订（2026-12-26）

以下与上文 Decisions 不同，以这里为准；理由见 tasks.md 的实施记录。

- **MCP**：SDK 是 2.x，`MCPServer.streamable_http_app()` 挂在 `/mcp`，会话管理器在 FastAPI 的生命周期里启动。SDK 自带 DNS 重绑定防护，允许的 Host 来自 `MCP_ALLOWED_HOSTS`。`/mcp` 与 `/mcp/` 都可用。
- **定时任务**：procrastinate 3.12，用 `lock` 保证同一任务不并发。队列的表结构由 `python -m lumiq_api.worker --apply-schema` 写入，幂等。
- **索引读取**：镜像里有静态产物时读本地文件，否则走 `SITE_ORIGIN`。
- **每日重置**：不单独设任务。计数键自带日期。
- **向量检索**：本阶段没有实现，检索是纯词法。`EMBEDDING_*` 预留。
- **Python**：3.13。

## Open Questions

- 模型与 embedding 用哪一家、哪个型号（由站长的密钥决定，接口已抽象）。
- 三类限制的默认值是否合适，上线后按用量调。
- 留言是否需要邮件或 IM 通知。
- 是否需要在问答页展示"引用了哪些页面"的固定列表（当前设计是回答内嵌链接）。
