# Proposal

## Why

Lumiq 平台和旧官网即将下线，`www.lumiq.top` 要取代它们成为个人总入口，而仓库目前是空的。访客主要从别处分享的深链接直达单个案例页，所以站点的核心资产是"可验证的证据"，不是首页的视觉效果。

同时已经明确的未来需求（对外 API、MCP、站内 Agent、GIS、three.js、小程序）都依赖三条现在就要定下的边界，否则将来是重写而不是追加：内容是带 schema 的数据；web 没有服务端逻辑；服务端能力只有一个实现。本 change 只交付第一阶段，但把这三条边界落进目录和数据契约里。

## What Changes

- 新建 monorepo 骨架：pnpm workspaces，`content/`、`apps/web/`、`packages/shared/`、`infra/`。
- 新建 `apps/web`：Next.js（App Router，TypeScript），静态导出，Tailwind + 设计 token。
- 新建 `content/`：作品案例与文章的 MDX，带 Zod schema 的 frontmatter；最强案例同时有中文和英文。
- 新建页面：首页、作品列表与详情、文章列表与详情、关于、联系。中文在根路径，英文在 `/en/`。
- 新建公开内容索引：构建时产出 `/content/*.json`，作为将来 API、MCP、小程序读取内容的唯一契约。
- 新建交付链路：静态站的 Docker 镜像、给外部 nginx 的配置建议文档、CI（lint、类型检查、构建、内容校验、密钥扫描）。
- 更新 `AGENTS.md`：写入真实的命令和项目规则。

不做（留给后续 change）：`apps/api`、数据库、Agent、MCP、文库页面、读书笔记、简历页、RSS、评论、统计、域名邮箱，以及任何旧服务的下线工作。

## Capabilities

### New Capabilities

- `content-pipeline`：`content/` 下的 MDX 内容按 schema 校验、按语言组织，并在构建时产出类型化记录和公开 JSON 索引。
- `site-pages`：静态站的路由与语言、导航规则，以及首页、案例页、文章、关于、联系各类页面的内容要求。
- `static-delivery`：构建产物完全静态、内容校验拦截构建、Docker 镜像单端口托管并带健康检查、CI 执行检查与密钥扫描。

### Modified Capabilities

（无。项目尚无既有 spec。）

## Impact

- **代码**：整个仓库树都是新增，没有需要修改的既有代码。
- **依赖**：Next.js、React、Tailwind、MDX 编译库（velite 或 Content Collections，搭骨架时先验证对当前 Next 版本的兼容）、Zod、Biome、Vitest、pnpm。
- **外部系统**：无。第一阶段不接数据库、不接任何 API。仓记、大霄、PostFlow、Anthology 的子域不受影响，案例页只外链过去。
- **内容**：案例页和文章由站长本人撰写，工程侧提供结构、schema 和示例。联系页使用的邮箱由站长提供。
- **仓库策略**：GitHub 公开仓库，任何密钥、数据库地址、账号都不得进入提交。
