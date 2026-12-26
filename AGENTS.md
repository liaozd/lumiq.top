# AGENTS.md

给在本仓库工作的 agent 的说明。

## 这是什么

`www.lumiq.top` 的个人总入口站点：作品案例、文章、关于、联系，中文在根路径，英文在 `/en/`。访客多数从深链接直达案例页。Next.js 静态导出，Docker 单镜像部署，前面的 nginx 不在本仓库内。

## 命令

在仓库根目录：

```sh
pnpm install
pnpm lint         # Biome（只检查代码文件，不碰 Markdown 和 content/）
pnpm typecheck    # pnpm -r typecheck
pnpm test         # Vitest：内容层、schema、语言切换
pnpm build        # apps/web：先跑内容校验与索引生成，再 next build
```

在 `apps/web` 下：`pnpm dev` 本地开发，`pnpm content` 只生成公开索引。

镜像在仓库根目录构建：`docker build -f apps/web/Dockerfile .`。

## 目录

```
content/            唯一的公开内容来源. push 即公开
  works/  posts/    <slug>.<zh|en>.md(x)
  pages/            about / contact / home（首页只用 home 的标题和摘要）
  media/            图片
  _templates/       不发布, 新建内容照着抄
packages/shared/    frontmatter 的 Zod schema 和公开索引记录的类型
apps/web/           Next.js. src/lib/content.ts 是内容层, scripts/build-content.ts 生成 /content/*.json
infra/nginx/        给外部 nginx 的配置建议, 不进部署链路
openspec/           需求与变更. 动手前先读 openspec/changes/ 里对应的 change
```

规则：`content/` 不属于任何一个 app；一个 app 没有真实的页面或接口之前不建目录。

## 三条边界

改动前先确认没有破坏它们：

1. **内容是带 schema 的数据。** `content/` 里的 MDX 在构建时同时产出页面和 `/content/*.json`。将来的 API、MCP、小程序都读这份索引，页面只是读者之一。不要把内容搬进数据库或只在页面里硬编码。
2. **web 没有服务端逻辑。** `apps/web` 是静态导出，运行时没有 Node 进程，没有 API 路由和 middleware。服务端能力留给以后的 `apps/api`。
3. **`apps/web` 只做渲染和浏览器端组件。** 不要在这里写业务逻辑。

## 内容规则

- frontmatter 不合规、案例正文的前六个二级标题不是"问题 / 本人角色 / 技术方案 / 可验证结果 / 演示·代码·截图 / 边界与不足"、站内链接指向不存在的 slug，这三种情况都会让构建失败。错误信息里有文件路径和字段。
- 某语言没有内容的页面不生成；主导航只列出有内容的栏目。
- 案例 frontmatter 的 `links.product` 存在时案例页只外链；没有站点而 `download` 存在时提供下载入口。案例页不出现定价或订阅。
- 不想公开的批注不要放进 `content/`，留在仓库外。

## 写代码的约定

- TypeScript strict，Biome 管格式和 lint：单引号，不加分号，行宽 100。
- 注释和文档用中文，标识符用英文。
- 需要读 `content/` 的逻辑写成接收 `root` 参数的纯函数（见 `src/lib/content.ts`），页面和构建脚本共用，测试用临时目录做夹具。
- 站内地址一律通过 `src/lib/urls.ts` 的 `hrefFor` 生成，不要手拼 `/en/`。
- 客户端组件不能 import `@/lib/content`（里面有 `node:fs`），只用 `@/lib/urls`。
- 重库（three.js、地图）以后只能放在 `src/components/demos/` 里懒加载。

## 公开仓库

GitHub public。不要提交 `.env`、密钥、数据库地址、内网 IP、任何账号；不要把它们写进文档或本文件。需要环境变量时提供只含占位符的 `.env.example`。CI 里有 gitleaks 扫描。

## 规划

当前阶段只交付静态站。`apps/api`（FastAPI + PostgreSQL）、Agent、MCP、文库页面、小程序都不在本阶段范围，规划见 `openspec/changes/add-personal-site-phase-1/design.md`。
