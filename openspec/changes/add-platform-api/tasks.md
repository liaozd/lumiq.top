# Tasks

## 1. 服务骨架与静态托管

- [x] 1.1 建 `apps/api`：uv、pyproject、ruff、pytest、`src/lumiq_api` 包，`main.py` 里一个健康检查端点，验证 `uv run pytest` 与 `uv run ruff check .` 通过
- [x] 1.2 实现 `settings.py`（pydantic-settings）与 `.env.example`，验证：缺少必需变量时启动失败并指出变量名，`.env` 被 `.gitignore` 忽略
- [x] 1.3 用 StaticFiles 托管 `apps/web/out`，静态挂载放在所有 API 路由之后，验证：根路径、案例页、`/content/*.json` 从同一端口可访问，不带斜杠的地址相对重定向到带斜杠
- [x] 1.4 写 Dockerfile（node 构建 + Python 运行）和 compose（web、worker 两个服务），删除 `apps/web/nginx.conf`，验证：在有 docker 的机器上构建并启动后 `/healthz` 返回 200

## 2. 数据库与迁移

- [x] 2.1 实现 `db.py`（async engine、连接池、按 `DATABASE_URL` 决定是否启用），验证：未配置数据库时服务仍能提供静态页面，依赖数据库的端点返回未就绪
- [x] 2.2 建 Alembic 与首批迁移：用量、预算计数、留言、内容向量（可选），验证：对空库执行 `alembic upgrade head` 得到全部表
- [x] 2.3 实现 `/readyz`，报告索引、数据库、模型配置三项状态，验证：数据库不可达时存活检查成功、就绪检查失败并列出该项
- [ ] 2.4 把 PostgreSQL 的测试接到 CI 的 service 容器上，验证：CI 里迁移与数据库测试通过

## 3. 内容接口

- [x] 3.1 实现 `content/` 模块：拉取 `/content/*.json`、带 ETag 的缓存、定时刷新，Pydantic 模型镜像 `packages/shared` 的记录类型，验证：单测覆盖解析、刷新失败保留旧数据
- [x] 3.2 实现 `content/services.py`：搜索、按 slug 读取、按语言筛选、按需求推荐（词法匹配排序），附单测，验证：中英文查询都能命中且排序稳定
- [x] 3.3 实现 REST 端点：列表、详情、按语言筛选，只允许 GET，带 ETag 与 304，验证：接口测试覆盖 200、404、405、304
- [x] 3.4 内容检索的切分规则与 `apps/web` 的搜索保持一致，验证：同一份样例在两边切分结果相同的对照测试通过

## 4. 限流与预算

- [x] 4.1 实现按客户端地址的限流中间件，`TRUST_PROXY` 开启时才读转发头，地址脱敏后存储，验证：单测覆盖未开启信任时代理头不生效
- [x] 4.2 实现预算模块：每地址每日次数、全站每日 token、单次输出上限，先扣后用，验证：单测覆盖触顶后不调用模型
- [x] 4.3 实现 CLI 的 `usage` 命令查看当日用量，验证：输出包含次数、token、耗时，且不含任何提问文本

## 5. 联系留言

- [x] 5.1 实现留言的模型、提交端点与三道防垃圾（诱饵、每地址每小时 5 次、邮箱校验），验证：接口测试覆盖成功、诱饵静默丢弃、超频拒绝、格式错误
- [x] 5.2 实现 CLI：`inquiries list --unread`、`show`、`read`、`archive`，验证：命令输出按时间倒序且标记状态生效
- [x] 5.3 在 `apps/web` 的联系页加表单，保留邮箱入口，验证：提交成功显示确认，校验失败不发请求

## 6. MCP

- [x] 6.1 挂载 MCP 服务端（streamable HTTP，无状态），注册五个只读工具，全部调 `services.py`，验证：列出工具不含写入类，同一 slug 经接口与工具读取结果一致
- [x] 6.2 工具结果都带规范 URL，条数有上限，验证：工具测试断言每条结果含 `https://www.lumiq.top` 地址
- [x] 6.3 MCP 路由接受限流，并受环境变量开关控制是否开放，验证：关闭时返回 404

## 7. Agent

- [x] 7.1 实现 LangGraph 图：范围判断、检索、作答、引用校验，范围与校验节点不调模型即可拒答，验证：单测用脚本化的模型走通全链路
- [x] 7.2 实现引用校验：回答中的站内链接必须来自检索结果，否则替换为保守回答，验证：单测构造带假链接的回答，访客侧收到保守回答
- [x] 7.3 Agent 不配置任何写工具；访客要求代为操作时固定回复并给联系页地址，验证：单测覆盖邮件、提交表单两类要求
- [x] 7.4 实现 Agent 端点（流式状态加一次性回答）与预算接线，验证：触顶时返回固定文案且模型未被调用
- [ ] 7.5 用真实模型跑一组固定问题（站内有、站内没有、无关、要求代写邮件），人工核对回答与引用，验证：结果记录在测试夹具里
- [x] 7.6 在 `apps/web` 加问答页，匿名可用，输入框附近有 AI 说明，验证：页面构建为静态文件并能调用同源接口

## 8. 定时任务与收尾

- [x] 8.1 选定队列库（procrastinate 或 PgQueuer）并实现 worker，三个任务：刷新索引、每日重置、清理 30 天前用量，验证：单测覆盖同一任务不并发
- [ ] 8.2 向量检索（可选）：pgvector 可用且有 embedding 配置时，同步任务为内容算向量，验证：清空向量表后同步任务能从索引完整重建
- [ ] 8.3 CI 增加 Python 侧检查：ruff、类型检查、pytest，验证：推一个有类型错误的分支使 CI 失败
- [x] 8.4 更新 `infra/nginx/README.md` 和 `AGENTS.md`：新进程、环境变量、CLI 用法，验证：按文中命令逐条执行成功
- [ ] 8.5 上线后按 `infra/nginx/README.md` 联调外部 nginx，验证：MCP 与 Agent 的流式响应不被缓冲截断，转发头配置正确
- [ ] 8.6 对照五个 spec 的每个 Scenario 逐条核对，验证：全部通过，或有记录在案的豁免

## 实施记录（2026-12-26）

已验证的部分：

- `uv run ruff check .`、`uv run mypy src` 干净；`uv run pytest` 67 个测试通过，其中数据库、限流、预算、留言、迁移、Agent 的流式接口和 MCP over HTTP 跑在一个临时的本机 PostgreSQL 14 上。
- 服务实际启动后走通过：静态页面（首页、案例页、不带斜杠的地址 307 到带斜杠）、`/readyz`、内容接口的 200 / 304 / 404 / 405、推荐、留言提交与诱饵拦截、`/mcp` 与 `/mcp/` 的初始化和 `tools/list`（五个工具）、Host 不在白名单 421、Origin 不符 403。
- 两个定时任务（刷新索引、清理过期用量）通过 worker 实际执行成功。
- 命令行验证过：留言列表与标记、用量汇总、`check-config`。

没有做或没有验证的：

- 1.4：已于 2026-12-27 验证，见 `local-sqlite-dev-loop`。镜像在本机构建成功，compose 起来后 `/healthz` 200、`/readyz` 200，web 与 worker 都在跑。过程中修掉 Dockerfile 的一个 bug：Python 阶段在 `/repo` 下 `uv sync`，打出来的项目包里没有代码，容器里 import 不到 `lumiq_api`；改成在 `/repo/apps/api` 下 sync。验证用的是 SQLite，PostgreSQL 下的 compose 没有跑过。之后（2026-12-27）站长决定定时任务嵌在 web 进程里、默认只起一个容器，见 `local-sqlite-dev-loop` 的实施记录；`platform-runtime` 的"两种进程"要求已改成"默认一个进程"。
- 2.4、8.3：CI 的 Python 任务已写进工作流，没有推送到 GitHub，没有在 Actions 上跑过。
- 7.5：没有真实模型的密钥，Agent 只用脚本化的模型测过链路和防线，没有用真实模型跑过固定问题。
- 8.2：向量检索没有实现。当前检索是纯词法，功能完整；`EMBEDDING_*` 配置项已预留但不生效。
- 8.5：外部 nginx 联调，要等部署。
- 8.6：`platform-runtime` 里"重建派生数据"一条因向量检索未实现而没有对应物；"同一任务不并发"靠队列的锁，没有写专门的并发测试。

与 design 的出入：

- MCP SDK 实际装到的是 2.x：`FastMCP` 已改名为 `MCPServer`，它的会话管理器要在应用的生命周期里显式启动，并且自带 Host 校验，所以多了 `MCP_ALLOWED_HOSTS` 配置和一个把 `/mcp` 转成子应用期望路径的转发层。
- procrastinate 实际是 3.12：没有 `unique` 参数，改用 `lock`；队列自己的表由 `--apply-schema` 写入，这一步做成了幂等。
- 已发布索引的读取：同一个镜像里带静态产物时直接读本地文件，否则走 HTTP。内容仍是"已发布的产物"，不是仓库里的原始内容。
- "每日重置"没有单独的任务：计数键自带日期，新的一天自然归零；每日任务只清理 retention 之前的记录。
- Python 用的是 3.13（本机已有），不是 3.12。
- 联系表单的限流按自然日的计数近似"每小时"，键里没有小时。

## Workflow follow-up

- 先归档 `add-personal-site-phase-1` 与 `add-library`，再实施本 change。
- 第一阶段归档后，补一个 change 把 `static-delivery` 里"镜像只含静态文件、没有服务进程"的两条要求标为移除。
- 满足项目评审要求后归档本 change。
