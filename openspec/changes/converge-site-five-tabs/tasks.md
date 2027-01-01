# Tasks

## 1. 规格基线

- [x] 1.1 同步或归档 `add-personal-site-phase-1`、`add-library`、`add-platform-api` 到 `openspec/specs/`，验证 `openspec list --specs` 能看到本变更要修改的八个能力，`openspec validate converge-site-five-tabs` 通过

## 2. 内容与构建索引收敛

- [x] 2.1 删除 `content/posts/` 三篇、`content/pages/contact.zh.mdx`、`content/_templates/post.zh.md`，把 `content/pages/about.zh.mdx` 中指向 `/posts/` 的链接改指 `/library/`，验证 `pnpm build` 的内容校验步骤不报站内死链
- [x] 2.2 从 `packages/shared/src/index.ts` 移除文章 frontmatter 与记录类型，从 `apps/web/src/lib/content.ts` 移除 `posts`、`PostFrontmatter`、`postRecord`、`postsIn`、`sortPosts` 及文章跨文件校验场景，验证 `pnpm typecheck` 通过
- [x] 2.3 更新 `apps/web/scripts/build-content.ts` 不再产出 `posts.json`，搜索索引输入只含 `works` 与 `library`，验证构建产物 `apps/web/public/content/` 中只有 `works.json`、`library.json`、`search.json`
- [x] 2.4 更新 `apps/web/src/lib/content.test.ts` 的相关夹具与用例，验证 `pnpm test` 通过

## 3. 前端导航、页面与路由

- [x] 3.1 改 `apps/web/src/lib/content.ts` 的 `navItems` 顺序为 `作品 | 知识库 | Agent | 搜索 | 关于`（按内容显示，Agent 与搜索常驻），并改 `messages.ts` 中文导航文案 `library` 为「知识库」、中文 tab 文案 `ask.title` 为「Agent」、搜索 placeholder 与类型标签去掉文章，验证中英文导航渲染顺序与文案符合 `site-pages`、`site-search`
- [x] 3.2 改 `HomePage` 只保留能力主张、精选案例、独立产品三块，去掉联系 CTA 与最新文章；改 `SimplePage` 去掉联系表单分支，验证首页与关于页渲染不含文章和联系入口
- [x] 3.3 删除 `(zh)/posts/`、`(en)/en/posts/`、`(zh)/contact/` 路由文件，改 `(zh)/ask/page.tsx` 与 `(en)/en/ask/page.tsx` 去掉 `NEXT_PUBLIC_ENABLE_ASK` 门控，验证构建产物中不存在 posts/contact 目录且始终存在 ask 页面
- [x] 3.4 更新 `apps/web/src/app/sitemap.ts` 与 `apps/web/src/lib/site.ts` 的 `knownPaths` 去掉 posts 与 contact，把 ask 纳入已知路径，验证 sitemap 不包含已删路径且语言切换能正确回退
- [x] 3.5 更新 `apps/web/src/components/lang-switch.test.ts` 与其余前端测试夹具中指向 `/posts/` 的路径，验证 `pnpm lint`、`pnpm typecheck`、`pnpm test` 全部通过

## 4. 前端搜索

- [x] 4.1 从 `apps/web/src/lib/search.ts` 的 `SearchType` 移除 `post`，改 `apps/web/src/components/search-page.tsx` 的类型标签与 noscript 兜底链接（指向 `/works/` 或 `/en/works/`），验证 `apps/web/src/lib/search.test.ts` 与 `pnpm test` 通过

## 5. 服务端内容接口与 MCP

- [x] 5.1 从 `apps/api/src/lumiq_api/content/schema.py`、`store.py`、`services.py` 移除文章类型与 `list_posts`/`get_post`，`ALL_TYPES` 收敛为 `("works", "library")`，验证 `uv run pytest` 中内容与检索测试通过
- [x] 5.2 从 `apps/api/src/lumiq_api/api/content.py` 移除文章端点、从 `apps/api/src/lumiq_api/mcp/server.py` 移除「列出文章」「读取文章」两个工具并把搜索范围限制为作品与知识库，验证 MCP `tools/list` 只返回三个工具且与 REST 结果同源
- [x] 5.3 更新 `apps/api/tests/` 中文章相关的接口与 MCP 夹具，验证 `uv run ruff check .`、`uv run mypy src`、`uv run pytest` 通过

## 6. Agent 知识源与文案

- [x] 6.1 把 `apps/api/src/lumiq_api/agent/graph.py` 的 `AGENT_TYPES` 改为 `("works", "library")`，链接正则与 `TYPE_DIR` 覆盖 `library`，验证单测里引用知识库页面的回答通过校验、编造链接的回答仍被拦截
- [x] 6.2 删除 `CONTACT_URL` 与拒答/范围说明文案中对 `/contact/` 和「文章」的引用，改为引导作品与知识库，验证 `uv run pytest` 中 Agent 文案、预算与无写工具测试通过
- [x] 6.3 更新 `apps/web/src/components/ask-page.tsx` 与 `messages.ts` 的 `ask.disabled` 文案，不再指向联系页，验证页面在 `ENABLE_AGENT=false` 时提示暂未就绪且无联系页链接

## 7. 留言能力移除与数据库迁移

- [x] 7.1 从 `apps/api/src/lumiq_api/main.py` 移除 `inquiries` 路由注册，删除 `api/inquiries.py`、`inquiries/` 与 CLI 中留言相关命令，验证 `uv run pytest` 中不再有留言端点且 `/api/v1/inquiries` 落到 404
- [x] 7.2 新增 Alembic 迁移删除留言表并更新 `models.py`，在迁移说明中提示先导出未处理留言，验证空库执行 `alembic upgrade head` 后表清单不含留言表
- [x] 7.3 更新 `apps/api/tests/` 中留言相关测试与夹具，验证 `uv run ruff check .`、`uv run mypy src`、`uv run pytest` 通过

## 8. 文档与整体验证

- [x] 8.1 更新 `AGENTS.md`、`README.md`、`.env.example` 与 `apps/web/.env.example`：移除文章/联系/留言/`NEXT_PUBLIC_ENABLE_ASK` 的描述，写明知识库界面名与五 tab 结构，验证文档中不再出现失效路径与开关
- [x] 8.2 全量验证：`pnpm lint && pnpm typecheck && pnpm test && pnpm build`、`uv run ruff check . && uv run mypy src && uv run pytest`，并检查 `apps/web/out` 内不存在 `/posts/`、`/contact/` 页面及指向它们的站内链接

## Workflow follow-up

- 归档 `converge-site-five-tabs` 前对照八个能力的 delta spec 逐条核对 Scenario。
- 部署前先导出数据库中尚未处理的留言，再执行新迁移和镜像发布。
