/**
 * 构建前的内容步骤：校验 `content/`，生成公开索引 `/content/*.json` 和搜索索引。
 * 任何一处不合规都会以非零状态退出，使构建失败。
 */

import fs from 'node:fs'
import path from 'node:path'
import { gzipSync } from 'node:zlib'
import { buildRecords, CONTENT_ROOT, loadContent, validateContent } from '../src/lib/content'
import { buildSearchIndex, SEARCH_INDEX_MAX_GZIP_BYTES, type SearchInput } from '../src/lib/search'

function write(dir: string, name: string, data: unknown): number {
  const json = JSON.stringify(data)
  fs.writeFileSync(path.join(dir, name), json)
  return gzipSync(json).length
}

function main() {
  const root = process.env.LUMIQ_CONTENT_ROOT ?? CONTENT_ROOT
  const outDir = path.join(process.cwd(), 'public', 'content')
  const content = loadContent(root)
  validateContent(content)
  const records = buildRecords(content)

  fs.rmSync(outDir, { recursive: true, force: true })
  fs.mkdirSync(outDir, { recursive: true })
  write(outDir, 'works.json', records.works)
  write(outDir, 'posts.json', records.posts)
  write(outDir, 'library.json', records.library)

  // 搜索覆盖全部已发布内容；地址用站内相对路径
  const inputs: SearchInput[] = [...records.works, ...records.posts, ...records.library].map(
    (r) => ({
      id: `${r.type}:${r.lang}:${r.slug}`,
      type: r.type,
      lang: r.lang,
      title: r.title,
      summary: r.summary,
      body: r.body,
      url: r.url.replace(/^https:\/\/www\.lumiq\.top/, ''),
    }),
  )
  const searchBytes = write(outDir, 'search.json', buildSearchIndex(inputs))
  if (searchBytes > SEARCH_INDEX_MAX_GZIP_BYTES) {
    throw new Error(
      `搜索索引 gzip 后 ${searchBytes} 字节，超过上限 ${SEARCH_INDEX_MAX_GZIP_BYTES}。请缩短 search.ts 里的 BODY_LIMIT`,
    )
  }

  console.log(
    `内容索引已生成：${records.works.length} 个作品，${records.posts.length} 篇文章，${records.library.length} 条文库；搜索索引 gzip 后 ${(searchBytes / 1024).toFixed(1)} KB`,
  )
}

try {
  main()
} catch (error) {
  console.error((error as Error).message)
  process.exit(1)
}
