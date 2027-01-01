# AGENTS.md

给在本仓库工作的 agent 的说明。

## 这是什么

`www.lumiq.top` 的个人总入口：作品、知识库、Agent、搜索、关于，是一个 Next.js 静态站；外加一个 Python 服务 `apps/api`，提供内容接口、MCP 和站内问答 Agent。中文在根路径，英文在 `/en/`。访客多数从深链接直达案例页。

一个 Docker 镜像、两处部署：web（远程服务器，uvicorn 可多进程）和 worker（本地服务器，只跑定时任务），用 Ansible 一起部署；前面的 nginx 不在本仓库内。GitHub public 仓库。

## 命令

在仓库根目录（前端）：

```sh
pnpm install
pnpm lint         # Biome，只检查代码文件
pnpm typecheck    # pnpm -r typecheck
pnpm test         # Vitest：内容层、schema、搜索、语言切换
pnpm build        # 先校验内容并生成索引，再 next build
```

在 `apps/api` 下（服务）：

```sh
uv sync
uv run ruff check .
uv run mypy src
uv run pytest                          # 数据库相关的测试默认跑在临时 SQLite 上
uv run alembic upgrade head            # 业务表，需要先设 DATABASE_URL
uv run python -m lumiq_api.worker --apply-schema   # 队列的表，只需一次；SQLite 下自动跳过
uv run uvicorn lumiq_api.main:app --port 8000
```

Python 依赖装得慢时，是 uv 不读 pip 的镜像配置：临时加 `UV_INDEX_URL` 指向镜像源，不要写进仓库。

镜像在仓库根目录构建：`docker build -f apps/api/Dockerfile .`。

部署：在跑 worker 的那台机器的仓库根目录执行 `ansible-playbook infra/ansible/deploy.yml`（根目录 `ansible.cfg` 指向 `infra/ansible/deploy.ini`），见 `infra/ansible/README.md`。远程地址和密码只在 `deploy.ini` 这一个被忽略的文件里。

本地整站跑通：`scripts/dev.sh`（构建镜像 → 迁移 → 起 web，用 SQLite，端口被占时自动往后找）。配置分两份，都不进仓库：根目录 `.env` 是真实数据库（compose 默认读，占位符在 `.env.example`），`.env.local` 是本地 SQLite（`dev.sh` 生成并使用）。设了 `TEST_DATABASE_URL` 时数据库测试改跑那个库，CI 两种都跑。裸机启动和更多说明见 `apps/api/README.md`。

## 目录

```
content/            唯一的公开内容来源. push 即公开
  works/            <slug>.<zh|en>.md(x)
  library/          知识库条目 <slug>.<lang>.md(x)，一个来源一个文件
  pages/            about / home
  _templates/       不发布, 新建内容照着抄
packages/shared/    frontmatter 的 Zod schema 和公开索引记录的类型
apps/web/           Next.js 静态站. src/lib/content.ts 是内容层, src/lib/search.ts 是搜索索引
apps/api/           Python 服务. content/services.py 是唯一的内容实现, api/ mcp/ agent/ 都只调它
infra/nginx/        给外部 nginx 的配置建议, 不进部署链路
infra/ansible/      部署剧本. 真实清单和数据库配置都在 deploy.ini, 已被忽略, 只提交 deploy.example.ini
openspec/           需求与变更. 动手前先读 openspec/changes/ 里对应的 change
```

规则：`content/` 不属于任何一个 app；一个 app 没有真实的页面或接口之前不建目录。

## 四条边界

改动前先确认没有破坏它们：

1. **内容是带 schema 的数据。** `content/` 里的 MDX 在构建时同时产出页面和 `/content/*.json`。页面、内容接口、MCP、Agent 都读这份索引。不要把内容搬进数据库，也不要只在页面里硬编码。
2. **web 没有服务端逻辑。** `apps/web` 是静态导出，运行时没有 Node 进程，没有 API 路由和 middleware。它的页面只渲染，并通过浏览器调用同源的 `/api/v1`。
3. **服务端能力只有一个实现。** `apps/api/src/lumiq_api/content/services.py` 是唯一的内容实现，REST、MCP、Agent 都只调它。新增能力先加在这里。
4. **内容在 git，状态在数据库。** `apps/api` 只读站点发布的索引文件，数据库里只有用量和预算计数，不放任何内容正文。

## 内容规则

- frontmatter 不合规、案例正文的前六个二级标题不是"问题 / 本人角色 / 技术方案 / 可验证结果 / 演示·代码·截图 / 边界与不足"、站内链接指向不存在的 slug，这三种情况都会让构建失败。错误信息里有文件路径和字段。
- 某语言没有内容的页面不生成；主导航按 `作品 | 知识库 | Agent | 搜索 | 关于` 的顺序只列出有内容的栏目（Agent、搜索除外，始终存在）。
- 知识库条目 `publishAs: full` 时，`rights` 不能是 `summary-only`，并且必须填写 `rightsNote`，否则构建失败。已授权的写授权凭据；没拿到授权的转载用 `rights: unlicensed`，在 `rightsNote` 里如实说明，页面会照实显示"署名转载，未获授权"。
- 批注默认就是公开的，没有私有开关。不想公开的笔记不要写进仓库。
- 案例 frontmatter 的 `links.product` 存在时案例页只外链；没有站点而 `download` 存在时提供下载入口。案例页不出现定价或订阅。

## 前端约定

- TypeScript strict，Biome 管格式和 lint：单引号，不加分号，行宽 100。
- 注释和文档用中文，标识符用英文。
- 读 `content/` 的逻辑写成接收 `root` 参数的纯函数（`apps/web/src/lib/content.ts`），页面和构建脚本共用，测试用临时目录做夹具。
- 站内地址一律通过 `src/lib/urls.ts` 的 `hrefFor` 生成，不要手拼 `/en/`。
- 客户端组件不能 import `@/lib/content`（里面有 `node:fs`）。展示组件从 `@/components/ui` 引入；`@/components/site` 只给服务端组件用。
- 搜索索引在构建时生成，gzip 后上限 300 KB，超限时先缩短 `BODY_LIMIT`。
- `apps/web` 的 `tokenize` 和 `apps/api` 的 `content/tokenize.py` 必须逐字一致。改了 TS 侧之后运行 `pnpm --filter @lumiq/web exec tsx scripts/dump-tokenize.mjs` 重新生成夹具，Python 测试会对照它。

## 服务端约定

- Agent 的每一道防线都是代码，不是提示词：只检索作品和知识库；回答里的站内链接必须来自检索结果，否则整段替换；没有写工具；三类硬限制（每地址每日次数、全站每日 token、单次输出上限）在调用模型之前判断。
- 访客的客户端地址明文保存（`client_ip` 列），站长明确不做脱敏；用量表仍不记任何提问或回答的文本。
- 是否信任转发头由 `TRUST_PROXY` 决定，默认不信任。不要给 uvicorn 开 `--proxy-headers`。
- 新增配置项：加到 `settings.py`，同时更新 `.env.example`（只放占位符），有测试对照两者。
- 数据库结构用 Alembic 迁移管理，迁移独立执行，不放进容器启动脚本。
- 生产是 web 和定时任务分开部署：`EMBEDDED_WORKER=false`，web 用 `WEB_WORKERS` 开多进程，worker 单独一个容器、可以在另一台机器上。定时任务嵌在 web 进程里只用于本地单容器，这时 `WEB_WORKERS` 必须是 1；镜像启动 uvicorn 之前先跑 `lumiq-api check-config`，矛盾配置直接退出。
- 生产只用 PostgreSQL + procrastinate。SQLite 只给本地和测试用，由 `DATABASE_URL` 的协议头选择。方言差异只收在 `db.py`、`budget/limiter.py` 的 `_upsert`、`models.py` 和迁移文件里：不要在业务代码里写 `if sqlite`，新的 SQL 要在两种库上都能跑。定时任务的本体在 `worker/jobs.py`，SQLite 下由进程内的循环调度器执行。
- 功能默认关闭：`ENABLE_AGENT`、`ENABLE_MCP`；Agent 页常驻前端导航，开启后端开关即可使用。
- ruff 行宽 100；`api/` 下的 `Depends` 用法和 `agent/graph.py` 里的长中文文案已在 `pyproject.toml` 里豁免。

## 公开仓库

不要提交 `.env`、密钥、数据库地址、内网 IP、任何账号，也不要把它们写进文档或本文件。需要环境变量时提供只含占位符的 `.env.example`。CI 里有 gitleaks 扫描。

## 现状

知识库与站内搜索已实现，知识库已有首条条目（全文译文）。`apps/api` 的代码已落地：内容接口、MCP、Agent、定时任务。本地不装 PostgreSQL 就能跑测试和整站（`scripts/dev.sh`）。还没有验证的：用真实模型跑 Agent、外部 nginx 联调、CI 在 GitHub 上跑通、PostgreSQL 下的 compose 部署。详见 `openspec/changes/add-platform-api/tasks.md` 与 `openspec/changes/converge-site-five-tabs/tasks.md`。
