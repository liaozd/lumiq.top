# Tasks

## 1. 仓库骨架

- [x] 1.1 初始化 pnpm workspaces（根 `package.json`、`pnpm-workspace.yaml`、`.gitignore`、`.dockerignore`），验证 `pnpm install` 成功，且 `.env`、`node_modules/`、`out/` 出现在忽略列表中
- [x] 1.2 配置 Biome 与 TypeScript 基线（根 `biome.json`、基础 tsconfig、`lint` / `typecheck` / `test` / `build` 脚本），验证在空工作区上四个脚本都能跑通
- [x] 1.3 建 `packages/shared`：works 与 posts 的 Zod schema 和推导出的 TypeScript 类型，附 Vitest 单测覆盖合法与非法样例，验证 `pnpm test` 通过
- [x] 1.4 验证内容层库对当前 Next 版本的兼容：用一个最小 MDX 文件在静态导出下渲染成功，并把选定结果（velite / Content Collections / gray-matter + next-mdx-remote）回写到 design.md 的 Decisions 第 3 条

## 2. 内容层

- [x] 2.1 建立 `content/works`、`content/posts`、`content/media` 的目录约定，并放一份示例案例（同一 slug 的 `.zh.mdx` 与 `.en.mdx` 各一），验证示例通过 schema 校验
- [x] 2.2 实现内容加载与编译：读取 `content/`、按语言后缀关联、校验 frontmatter，失败时输出文件路径与出错字段；验证：临时删掉示例的必填字段，构建失败且报错包含该文件路径与字段名
- [x] 2.3 生成公开索引 `/content/works.json` 与 `/content/posts.json`，字段按 `content-pipeline` spec；验证：单测断言记录数等于已发布文件数，且双语示例的两条记录 slug 相同、语言不同
- [x] 2.4 实现站内引用校验：内容链接到不存在的 slug 时构建失败并指出所在文件；验证：加一个含坏链接的测试夹具，构建失败且错误信息包含该夹具路径
- [x] 2.5 实现缺失语言时不生成对应页面与索引条目；验证：加一篇只有中文的文章，构建产物中不存在 `/en/posts/<slug>/`，英文索引也不含该记录

## 3. 页面

- [x] 3.1 搭 `apps/web`：Next.js App Router、TypeScript、`output: 'export'`、`trailingSlash: true`、Tailwind 与 CSS 变量 token；验证 `pnpm build` 产出 `out/`，且页面是目录形式（如 `out/works/<slug>/index.html`）
- [x] 3.2 实现语言路由：中文在根路径、英文在 `/en/`；验证构建产物中 `/` 为中文首页、`/en/` 为英文首页，且英文首页不链接到没有英文版本的页面
- [x] 3.3 实现主导航组件，只列出有已发布内容的栏目；验证：`navItems` 的单测断言没有内容的栏目不进导航
- [x] 3.4 实现首页六个区块（能力主张、可验证证据、联系入口、精选案例、最新三篇文章、独立产品外链）；验证：`featuredWorks` 的单测断言最多三个、不足时不补位；构建产物里首页区块顺序正确、联系按钮指向联系页
- [x] 3.5 实现案例页：六段结构、独立成文、在线案例带新窗口打开的前往产品链接；验证：对示例案例页的渲染结果断言六个部分标题都存在
- [x] 3.6 实现案例页分工：由 frontmatter 字段决定只外链（产品有站点）或提供下载入口（产品无站点），有站点时不出现定价或订阅入口；验证：构建产物里两种 frontmatter 的案例页分别只出现外链或出现下载入口
- [x] 3.7 实现文章列表与文章页：按发布日期倒序、显示日期、外链原文；验证：`sortPosts` 的单测给三篇乱序文章，断言输出顺序
- [x] 3.8 实现关于页与联系页（介绍、当前在做的事、邮箱、来信说明）；验证：关于页渲染出介绍区块，联系页的邮箱是 `mailto:` 链接
- [x] 3.9 实现页面元数据与站点地图：每页独立标题和描述，站点地图只含已发布页面；验证：构建产物中站点地图的地址数等于已发布页面数

## 4. 内容（站长撰写，工程侧提供结构）

- [x] 4.1 站长撰写三个中文案例页（实际为仓记、PostFlow、prospectus-qa；大霄追踪因内容空态和人格权风险未用），每个符合六段结构；验证：三个文件通过 schema 校验，并出现在作品列表与首页精选
- [x] 4.2 站长撰写最强案例的英文版；验证：`/en/works/<slug>/` 可访问，且英文索引含对应记录
- [x] 4.3 站长撰写一至三篇文章；验证：文章出现在 `/posts/` 列表并按日期排序
- [x] 4.4 站长提供关于页与联系页文案和邮箱并填入；验证：两页内容完整，无占位文字

## 5. 交付

- [ ] 5.1 编写 `apps/web/Dockerfile`：多阶段构建，运行阶段用 nginx 托管 `out/`，提供 `/healthz`，关闭 `absolute_redirect` 与 `port_in_redirect`；验证：`docker build` 后 `docker run`，根路径与健康检查均返回 200，不带尾部斜杠的地址重定向到带斜杠且主机名正确
- [x] 5.2 编写 `infra/nginx/README.md`：转发头、流式接口缓冲与超时、静态直出三项配置建议；验证：文档包含三项配置示例
- [ ] 5.3 配置 GitHub Actions：Biome、`tsc`、Vitest、构建、gitleaks；验证：在 PR 上确认工作流跑通，且本地 `pnpm lint && pnpm typecheck && pnpm test && pnpm build` 全绿
- [x] 5.4 落实密钥规则：`.gitignore` 含 `.env`，gitleaks 配置入库；若引入任何环境变量则提供只含占位符的 `.env.example`；验证：在本地创建 `.env` 后 `git status` 不显示它
- [x] 5.5 更新 `AGENTS.md`：真实命令、目录规则、三条边界、公开仓库规则；验证：按文中的命令逐条执行成功

## 6. 集成验证

- [ ] 6.1 用 `docker run` 启动镜像，走通首页、案例深链接、文章、关于、联系和 `/en/` 六类入口，验证每页返回 200 且无占位文字，`/content/*.json` 可匿名读取
- [x] 6.2 对照 `content-pipeline`、`site-pages`、`static-delivery` 三个 spec 的每个 Scenario 逐条核对；验证：全部通过，或有记录在案的豁免

## 实施记录（2026-12-26）

- 5.1、6.1 的 Dockerfile、容器内 nginx 配置和 nginx 配置建议文档已写好，但本机没有安装 docker，`docker build` / `docker run` 没有执行过。需要在有 docker 的机器上补做验证。
- 5.3 的工作流文件已写好，本地 `pnpm lint && pnpm typecheck && pnpm test && pnpm build` 全绿；还没有推送到 GitHub，工作流没有在 Actions 上跑过，gitleaks 也未在本地执行。
- 6.2 的豁免：`static-delivery` 里"省略尾部斜杠被重定向"、"Docker 镜像"和"CI 检查"三组 Scenario 依赖 docker 或 GitHub，尚未验证；其余 Scenario 已由单元测试或构建产物核对。
- 第四组内容由 agent 依据产品档案和简历写成草稿，站长尚未逐句复核。上线前需要确认的事实：仓记的"1000+ 注册用户、首批 20 位付费用户"，PostFlow 的性能数字。
- 首批案例是仓记、PostFlow。曾起草过 prospectus-qa 的案例页，站长要求不放，已删除，首页、关于页和文章里的相关引用一并去掉。
- 大霄追踪未用：站点内容是空态，且围绕真实人物有人格权风险。
- PostFlow 的下载地址沿用旧产品页上已公开的网盘链接，提取码 `post` 写在正文里。

## Workflow follow-up

- 站长在外部 nginx 后面以 `www.lumiq.top` 上线镜像，并自行安排旧官网下线。
- 满足项目评审要求后归档本 change。
