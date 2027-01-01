# lumiq.top

个人总入口站点：作品、知识库、Agent、搜索、关于。静态导出，Docker 单镜像部署。

## 开发

```sh
pnpm install
pnpm dev          # 本地开发（在 apps/web 下运行 next dev）
pnpm test         # 内容层与 schema 的单元测试
pnpm lint         # Biome
pnpm typecheck
pnpm build        # 校验 content/、生成公开索引、静态导出到 apps/web/out/
```

## 内容

`content/` 是唯一的公开内容来源，push 即公开。文件名规则是 `<slug>.<zh|en>.md(x)`， frontmatter 的字段和案例正文的六段结构在 `content/_templates/` 里有模板。内容不合规时构建会失败并指出文件与字段。

更多约定见 [AGENTS.md](AGENTS.md)。
