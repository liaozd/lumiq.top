# Design

## Context

站点当前有六个主导航栏目（作品、文章、文库、关于、联系、搜索）和一个默认关闭的 `/ask/` 页面。`content/` 同时驱动静态页面、`/content/*.json`、浏览器搜索索引、REST、MCP 与 Agent，因此「删掉一个 tab」若不连同消费端一起收，会出现搜索命中死链、接口和 Agent 仍返回已删内容的问题。详见 proposal.md。

## Goals / Non-Goals

**Goals:**

- 中文主导航固定为 `作品 | 知识库 | Agent | 搜索 | 关于`，五项的消费链路与内容源完全一致。
- Agent 以作品 + 知识库为知识源，保留引用校验、预算/限流、无写工具、不保存问答文本四道防线。
- 内容索引、搜索索引、REST、MCP、数据库表与 OpenSpec 规格同步收敛，不留死链与残留能力。

**Non-Goals:**

- 不新增英文知识库或英文关于页内容，英文站继续按「有内容才进导航」显示。
- 不改动现有的语言切换机制、静态导出方式、部署拓扑或 nginx 配置。
- 不重做 Agent 的检索算法与模型接入；只改检索范围、入口和文案。

## Decisions

1. **全链路删除文章与联系，而不是只隐藏导航。**
   项目四条边界要求 `content/` 单一来源、web 无服务端、服务端能力单一实现。只改 `navItems` 会让文章继续出现在搜索、`/content/posts.json`、REST、MCP 与 Agent 上下文里，且联系表单与留言表仍占运维面。替代方案（仅隐藏）改动小但留下不一致，弃用。

2. **知识库只改界面文案，保留 `/library/` 与 `library` 类型。**
   导航显示「知识库」，URL、`content/library/`、`/content/library.json` 和索引类型 `library` 不变。这样已有条目的深链接和下游索引消费方不失效。替代方案（全量改名为 `knowledge`）语义更统一，但要迁移路径与索引契约，收益不抵成本。

3. **Agent 知识源改为作品 + 知识库。**
   `AGENT_TYPES` 从 `("works", "posts")` 改为 `("works", "library")`，链接提取与校验范围同步覆盖 `/library/`；`site-agent` 中「不得使用文库内容」的约束翻转。理由是知识库承载阅读积累、作品承载交付能力，两者共同构成对潜在客户的完整回答面。保留所有代码级防线：引用必须来自检索结果、三类硬限制在调用模型前判断、无任何写工具、不保存问答原文。

4. **Agent 前端常驻，后端开关保留。**
   移除 `/ask/` 的 `NEXT_PUBLIC_ENABLE_ASK` 构建期门控，页面始终生成并常驻导航；后端 `ENABLE_AGENT` 仍控制 `/api/v1/agent/chat`，关闭时页面提示暂未就绪且不再指向联系页。替代方案（前后端都默认打开）要求部署必填模型密钥，与「真实模型尚未在部署环境验证」的现状冲突；保留后端开关可让站点先上线五 tab 结构。

5. **首页三块，联系渠道彻底移除。**
   首页保留能力主张、精选案例、独立产品，去掉联系 CTA 与最新文章；`about.zh.mdx` 中指向 `/posts/` 的链接改指 `/library/`；`agent/graph.py` 去掉 `CONTACT_URL` 和所有联系页引导文案。联系页的邮箱随文件删除一并消失，不再迁移到关于页。

6. **英文站沿用「导航不含空栏目」。**
   `/en/` 没有知识库与关于页内容，因此显示 作品 / Agent / 搜索。不生成空壳英文页，也不把空栏目硬塞进导航产生 404。

7. **同步收敛服务端契约与数据库。**
   `packages/shared` 移除文章 schema 与记录类型；`apps/api` 移除 `list_posts`/`get_post`、`inquiries` 模块与路由、MCP 的两个文章工具（工具数 5 → 3）；新增 Alembic 迁移删除留言表；`search.ts` 与 `content/tokenize.py` 的切分规则保持不变（只减文档类型）。

## Risks / Trade-offs

- [未授权全文译文进入 Agent 上下文] → 唯一知识库条目是 `rights: unlicensed` 的全文译文，模型可能复述片段。缓解：检索结果只给摘要与有限正文片段、回答要求简短且引用必须来自命中页、权利说明在页面如实展示；站长已明确接受该风险。
- [历史文章与联系深链接失效] → 从外链点入将得到 404。缓解：`sitemap.ts` 不再列出、搜索与导航不再指向；若需要兼容旧链接，可在仓库外的 nginx 配置重定向。
- [删除留言表不可逆] → 迁移前必须先导出未处理留言；回滚镜像只能恢复代码，不能自动恢复已删表数据。
- [Agent tab 常驻但模型未配置] → 提问会收到暂未就绪提示。缓解：提示文案独立于联系页，明确说明功能尚未启用。
- [OpenSpec 主规格尚未同步] → 仓库目前没有 `openspec/specs/`，本变更的 `MODIFIED` / `REMOVED` 增量需要先同步或归档 `add-personal-site-phase-1`、`add-library`、`add-platform-api` 才有基线。缓解：实施第一步先完成规格同步/归档，再应用本变更。

## Migration Plan

1. 同步或归档既有三个 change，使 `openspec/specs/` 形成基线。
2. 删除 `content/posts/`、`content/pages/contact.zh.mdx` 与文章模板，改写 `about.zh.mdx`。
3. 前端收敛：内容层、导航、文案、首页、路由、sitemap、搜索、测试夹具与 `NEXT_PUBLIC_ENABLE_ASK` 门控。
4. 后端收敛：schema、索引加载、服务函数、REST、MCP、Agent 知识源与文案；新增删除留言表的 Alembic 迁移。
5. 验证：`pnpm lint/typecheck/test/build`、`uv run ruff check .`、`uv run mypy src`、`uv run pytest`，检查构建产物中不存在 posts/contact 路径与死链。
6. 部署：先导出留言，再按 `infra/ansible/README.md` 发布；回滚到上一版镜像可恢复页面与接口，留言表需依赖迁移前导出。
