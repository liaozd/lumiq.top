/**
 * 构建前的内容步骤：校验 `content/`，并生成公开索引 `/content/*.json`。
 * 任何一处不合规都会以非零状态退出，使构建失败。
 */
import fs from 'node:fs'
import path from 'node:path'
import { buildRecords, CONTENT_ROOT, loadContent, validateContent } from '../src/lib/content'

function main() {
  const root = process.env.LUMIQ_CONTENT_ROOT ?? CONTENT_ROOT
  const outDir = path.join(process.cwd(), 'public', 'content')
  const content = loadContent(root)
  validateContent(content)
  const records = buildRecords(content)

  fs.rmSync(outDir, { recursive: true, force: true })
  fs.mkdirSync(outDir, { recursive: true })
  fs.writeFileSync(path.join(outDir, 'works.json'), JSON.stringify(records.works, null, 2))
  fs.writeFileSync(path.join(outDir, 'posts.json'), JSON.stringify(records.posts, null, 2))

  console.log(`内容索引已生成：${records.works.length} 个作品，${records.posts.length} 篇文章`)
}

try {
  main()
} catch (error) {
  console.error((error as Error).message)
  process.exit(1)
}
