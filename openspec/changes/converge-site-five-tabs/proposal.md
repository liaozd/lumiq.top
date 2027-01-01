# Proposal

## Why

站点栏目和后端能力分散在「作品 / 文章 / 文库 / 关于 / 联系 / 搜索」六条线，加上默认隐藏的 Agent 页，访客路径和运维面都被拉长。现在把站点收敛成五个明确入口 —— 作品、知识库、Agent、搜索、关于 —— 让内容、搜索、内容接口、MCP 与 Agent 共享同一套精简后的知识边界，同时把未授权第三方译文之外的无关维护（文章与留言系统）彻底收掉。

## What Changes

- 主导航固定为五项，按顺序：`作品 | 知识库 | Agent | 搜索 | 关于`；「文库」界面文案改为「知识库」，保留 `/library/`、`content/library/` 与 `library` 索引类型，已有深链接不失效。
- **BREAKING** 全链路删除「文章」：`content/posts/`、中英文章列表与详情路由、`posts.json`、搜索的 `post` 类型、内容层 `posts` schema 与站内链接校验、首页「最新文章」与关于页文章链接、REST 与 MCP 的文章接口/工具。
- **BREAKING** 全链路删除「联系」：联系页、首页联系 CTA、留言表单、`inquiries` 表/接口/CLI，以及 Agent 拒答文案里对 `/contact/` 的引导。站点不再提供站内留言或邮箱入口。
- Agent 常驻：`/ask/` 不再受 `NEXT_PUBLIC_ENABLE_ASK` 构建期开关控制，直接进入主导航；后端 `ENABLE_AGENT` 开关保留，未配模型时页面提示暂未就绪，文案不再指向联系页。
- Agent 知识来源从「作品 + 文章」改为「作品 + 知识库」：放宽 `site-agent` 中「不得使用文库内容」的约束，让访客能看到站长的阅读与能力两条线；引用校验、预算/限流、无写工具、不保存问答文本等防线不变。
- 首页保留能力主张、精选案例、独立产品三块；英文站沿用「导航不含空栏目」，只显示有内容的栏目（当前为 作品 / Agent / 搜索）。
- 文案、站点地图、语言切换、测试夹具与 `AGENTS.md` 同步收敛。

## Capabilities

### New Capabilities

无。

### Modified Capabilities

- `site-pages`: 固定五项导航顺序与文案、首页区块、移除文章页与联系页、关于页内部链接。
- `content-pipeline`: 内容类型与公开索引只保留 `works`、`library`；移除文章相关 schema、排序与校验场景。
- `site-search`: 搜索范围与类型文案收敛为作品与知识库。
- `content-api`: 只读内容端点覆盖作品与知识库，移除文章端点。
- `mcp-tools`: 工具组从五个减为三个（搜索内容、读取作品、按需求推荐案例）。
- `site-agent`: 常驻入口、知识来源改为作品与知识库、移除联系页引导文案。
- `platform-runtime`: 数据库状态不再包含留言；无数据库时不再提及联系表单。
- `contact-inquiries`: 整项能力移除。

## Impact

- 内容：`content/posts/`（3 篇）、`content/pages/contact.zh.mdx`、`content/_templates/post.zh.md` 删除；`content/pages/about.zh.mdx` 改链接。
- 前端：`apps/web` 的路由、`navItems`、`messages`、`HomePage`、`SimplePage`、`SearchPage`、`sitemap.ts`、`knownPaths`、内容层与搜索索引构建脚本、Vitest 夹具。
- 后端：`apps/api` 的 `content/schema.py`、`content/store.py`、`content/services.py`、`api/content.py`、`api/inquiries.py`、`inquiries/`、`mcp/server.py`、`agent/graph.py`、`models.py`、Alembic 迁移、CLI、pytest 夹具；`.env.example` 与 `AGENTS.md`。
- 前提：仓库当前尚无 `openspec/specs/` 主规格，本变更的移除/修改增量需在既有 change（`add-personal-site-phase-1`、`add-library`、`add-platform-api`）同步或归档后应用。
