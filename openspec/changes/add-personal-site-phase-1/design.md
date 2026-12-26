# Design

## Context

动机见 proposal.md 的 Why。这里的约束只有四条：

- 仓库是空的，GitHub 公开。
- 站点最终以 Docker 单体部署，前面的 nginx 由腾讯云侧管理，不在本仓库的部署链路里。
- 访客多数从深链接直达案例页。
- 已经明确的未来需求（对外 API、MCP、站内 Agent、GIS、three.js、小程序）不在本 change 交付，但依赖现在定下的边界。

## Goals / Non-Goals

**Goals:**

- 定下三条边界，使未来每个需求都是"新增一个目录或路由"，而不是改已有代码。
- 案例页能独立成文，从任何入口进来都不缺上下文。
- 构建产物完全静态，可被任意静态服务器托管，也可被将来的 Python 进程托管。
- 公开内容有机器可读的索引，是未来 API、MCP、小程序的唯一数据契约。

**Non-Goals:**

- 不建 `apps/api`、不接数据库、不做 Agent 与 MCP。
- 不做文库页面、读书笔记、简历页、RSS、评论、统计、域名邮箱。
- 不处理任何旧服务的下线。
- 视觉设计只到"可读、黑白极简"，字体和动效后置。

## Decisions

### 1. 三条架构边界

1. **内容是带 schema 的数据，不是页面。** `content/` 里的 MDX 在构建时同时产出页面和 JSON 索引。页面只是索引的一个读者。
2. **web 没有服务端逻辑。** `apps/web` 只渲染内容和浏览器端交互组件，静态导出，运行时没有 Node 进程。
3. **服务端能力只有一个实现，三个门面。** 将来的 REST、MCP、站内 Agent 调用同一组工具函数。

备选是"内容进数据库"或"用 Next.js 的 API 路由做服务端"。前者破坏"构建出来的就是公开集合"，也做不了静态导出；后者会把服务端能力锁在 Node 里，而 MCP、Agent、GIS 处理都是 Python 的一等公民。

### 2. web 框架：Next.js（App Router，TypeScript，静态导出）

理由：仓记前端已在生产环境跑 Next.js，零学习成本；React 生态对 three.js（React Three Fiber）、地图（MapLibre）、小程序（Taro）都现成；内容站点以后要长出阅读页、控制台这类应用型页面时不用换框架。

备选 Astro：更轻、默认零 JS，但对新框架的学习成本和"内容站长成应用"时的模式都弱于 Next.js。Hugo 没有交互能力，排除。

### 3. 内容层：MDX + schema + 公开索引

- `content/` 放在仓库最外层，不属于任何一个 app。
- 文件名 `<slug>.<locale>.mdx`，同一 slug 的不同语言自动关联。文章可用 `.md`。
- 每类内容一个 Zod schema，校验失败即构建失败。
- 构建产出 `/content/works.json`、`/content/posts.json` 等，字段见 `content-pipeline` spec。
- 实施时的选择：不引入内容库，直接用 gray-matter 解析 frontmatter、next-mdx-remote/rsc 在服务端组件里编译正文，校验与索引逻辑自己写在 `apps/web/src/lib/content.ts`。这样少一个需要跟踪版本兼容的依赖，Next 16.5 下已验证可用。velite 和 Content Collections 作为备选没有采用。
- YAML 会把裸日期解析成 `Date`，schema 两种输入都接受并统一输出 `YYYY-MM-DD`。
- 内容不合规时抛出的 `ContentError` 逐条列出文件路径与字段，构建脚本以非零状态退出。
- 重复 slug、文件名不合规、frontmatter 不是合法 YAML，都在读取阶段报错，与 schema 校验无关。

### 4. 路由与语言

中文在根路径，英文在 `/en/`。URL 统一带尾部斜杠（`trailingSlash: true`）：静态文件服务器只认目录下的 `index.html`，不认 `cangji.html`。缺点是 Next 的 middleware 不可用于静态导出，语言切换靠页面内链接，不做自动跳转。

实施细节：

- 中英文各自是一个根布局（`src/app/(zh)/layout.tsx` 与 `src/app/(en)/en/layout.tsx`），分别输出 `<html lang>`。Next 不允许在一个根布局下切换 lang，所以不用顶层 `app/layout.tsx`。
- 语言切换是客户端组件，按当前路径推算对方地址；对方没有这一页时退回对方首页。
- 静态导出要求动态路由至少生成一页。某语言下没有内容的动态路由用占位 slug `_` 生成一个 404 页（文件名不允许以下划线开头，不会和真实内容冲突）。
- `sitemap.ts` 在静态导出下必须显式声明 `dynamic = 'force-static'`。
- 案例正文的六段结构由构建校验强制：前六个二级标题必须与模板一致（忽略空格与标点），英文版另有一套标题。

### 5. 案例页与产品站的分工

案例页写"怎么做的"，面向招聘方和甲方；产品自己的站点写"怎么用、怎么买"，面向用户。两者不重复，案例页外链过去。例外是 PostFlow：它现在的产品页挂在旧官网上，旧官网下线后新站的案例页是它唯一的网页，所以要承担下载入口。这与它的计费和分发如何调整无关，那部分由站长另行处理。

### 6. 样式

Tailwind + CSS 变量做设计 token（颜色、字号、间距）。草稿把视觉后置，token 让以后换视觉不碰内容、不碰组件结构。首版只做黑白极简。

### 7. 交付：镜像与反向代理

第一阶段镜像只托管静态文件，多阶段构建：

```
  阶段 1  node: 安装依赖 + 构建        -->  out/ (静态导出)
  阶段 2  nginx:alpine: 拷入 out/      -->  单端口, /healthz
```

第三阶段建 `apps/api` 时，Python 进程接管静态文件托管，这个 nginx 层移除，外部 nginx 配置不变。

外部 nginx 的配置写在 `infra/nginx/README.md`，只作建议，不进部署链路。三项必写：

- 透传 `X-Forwarded-For`、`X-Forwarded-Proto`。
- 为将来的 `/mcp`、`/agent` 关闭 `proxy_buffering`、拉长 `proxy_read_timeout`。
- 静态文件直出的 location 写法。

### 8. CI 与公开仓库

GitHub Actions 跑四件事：Biome（lint + 格式）、`tsc`、单元测试（Vitest）、构建（内含内容校验）。Biome 只检查代码文件，不碰 Markdown、MDX 和生成物。测试的范围是内容层、schema、排序与选择逻辑、语言切换这些纯函数，页面组件不单独写组件测试，由构建产物和集成验证覆盖。外加 gitleaks 密钥扫描。任一失败即红。

公开仓库的规则：`.env` 进 `.gitignore` 和 `.dockerignore`；需要配置时提供只含占位符的 `.env.example`；密钥只在运行时注入；CI 用 Actions 的 service 容器，不连真实库；文档和 `AGENTS.md` 不出现数据库地址、内网 IP、账号；`content/` 里的东西 push 即公开，不想公开的批注留在 Obsidian。

### 9. 未来能力的落点（供后续 change 对齐）

本 change 不实现，只记录位置，避免以后重新讨论。

| 需求          | 落点                                                                                              | 依赖本 change 的哪一条               |
| ------------- | ------------------------------------------------------------------------------------------------- | ------------------------------------ |
| 对外 REST API | `apps/api` 的 `/api/v1`，密钥与限额在这一层                                                       | 公开索引                             |
| MCP           | `apps/api` 的 `/mcp`，工具：搜案例、取案例、列文章、按需求推荐                                    | 同一组工具函数                       |
| 站内 Agent    | `apps/api` 内的模块，调同一组工具                                                                 | 同上                                 |
| GIS           | 浏览器端：`components/demos` 的 MapLibre 组件；瓦片：独立 GeoServer；重计算：`apps/api` 的 worker | 重库不进基础包                       |
| three.js      | `components/demos` 的 React Three Fiber 组件                                                      | 同上                                 |
| 小程序        | `apps/miniapp`（Taro），经 `apps/api` 读内容                                                      | 索引是数据；类型在 `packages/shared` |
| 英文扩展      | `.en.mdx` + `/en/`                                                                                | 路由和文件名已按语言规划             |

`apps/api` 的技术选型（到第三阶段再建）：FastAPI + SQLAlchemy 2.0 async + Alembic + `mcp` SDK + LangGraph + psycopg 3；外部 PostgreSQL，连接池用 SQLAlchemy 自带；定时任务用 PG 承载的异步队列（procrastinate 或 PgQueuer），已有 Redis 时可用 Celery；后台用 Typer CLI + SQL 客户端，SQLAdmin 可选。边界是**内容在 git，状态在 Postgres**：数据库只放能从内容重建的派生数据（向量索引）和 git 放不了的状态（密钥、用量、留言、会话）。

### 10. 目录

```
lumiq.top/
  content/                      # 唯一事实源. 构建出来的 = 公开集合
    works/                      # <slug>.<locale>.mdx
    posts/                      # <slug>.<locale>.md
    media/                      # 截图, 封面
  apps/
    web/
      src/app/[locale]/         # /, /works, /works/[slug], /posts, /posts/[slug], /about, /contact
      src/components/
      src/components/demos/     # three.js / GIS 组件只放这里, 懒加载 (本 change 只建目录约定)
      src/lib/                  # 读 content/, 编译 MDX, 产出索引
      Dockerfile
    api/                        # 第三阶段再建, 本 change 不创建
    miniapp/                    # 有小程序需求时再建, 本 change 不创建
  packages/
    shared/                     # web 和 miniapp 共用的 TypeScript 类型
  infra/
    nginx/README.md             # 给外部 nginx 的配置建议
  .github/workflows/ci.yml
  infra 之外：apps/web/Dockerfile、apps/web/nginx.conf（容器内静态服务器）
  openspec/
  AGENTS.md
```

规则：一个 app 没有真实的页面或接口之前不建目录，不放假脚手架。

## Risks / Trade-offs

- [内容层依赖与 Next 版本的兼容] → 已按 Decisions 第 3 条处理：不用内容库，只用 gray-matter 与 next-mdx-remote/rsc。升级 Next 时以 `pnpm build` 作为回归。
- [内容是瓶颈：3 个案例和文章要靠站长写] → 工程侧先交付结构、schema 和一份示例文件；先写内容再打磨视觉。
- [静态导出没有按需刷新，图片不自动优化] → 接受。推送即重建；图片在构建时处理或用自定义 loader。
- [尾部斜杠的重定向行为取决于静态服务器，可能重定向到内部端口或主机名] → 容器内 nginx 关闭 `absolute_redirect`、`port_in_redirect`；接入时实测。
- [公开仓库手滑提交密钥或私人批注] → gitleaks 扫描；`.gitignore` 覆盖；私人批注只留在 Obsidian。
- [外部 nginx 不在本仓库控制，将来的流式接口可能被缓冲] → 配置建议文档先写明；`apps/api` 建立时联调验证。
- [PostFlow 的产品页随旧官网消失] → 案例页承担下载入口；下载包的托管位置由站长决定。
- [个人备案对站点内容的约束] → 站长决定暂不作为设计条件，此处只记录，不做处理。

## Migration Plan

1. 搭骨架、写内容、CI 通过。
2. 构建镜像，在外部 nginx 后面以 `www.lumiq.top` 上线；旧官网的下线由站长自行安排。
3. 回滚：静态站无状态，重新部署上一个镜像标签即可。

## Open Questions

- 首批三个案例选哪几个（建议仓记、PostFlow、大霄追踪，DubFlow 作为技术深度备选）。
- 联系页用哪个邮箱。
- 镜像是在服务器上构建还是推送到镜像仓库，取决于站长现有的部署流程。
- 统计工具以后再定，第一阶段不接。
