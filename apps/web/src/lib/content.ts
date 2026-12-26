import fs from 'node:fs'
import path from 'node:path'
import {
  type ContentRecord,
  contentRecord,
  DEFAULT_LANG,
  type Lang,
  type PageFrontmatter,
  type PostFrontmatter,
  pageFrontmatter,
  postFrontmatter,
  SITE_ORIGIN,
  type WorkFrontmatter,
  workFrontmatter,
} from '@lumiq/shared'
import matter from 'gray-matter'
import { hrefFor } from './urls'

/**
 * 内容层：`content/` 是唯一的公开来源。
 * 这里的每个函数都是纯函数，`root` 由调用方传入，构建脚本和页面共用同一套逻辑。
 */

/** 仓库根下的 content 目录。页面和构建脚本都在 apps/web 下运行。 */
export const CONTENT_ROOT = path.resolve(process.cwd(), '../../content')

const SKIP_PREFIXES = ['_', '.']

export interface Issue {
  file: string
  path: string
  message: string
}

/** 内容不合规时抛出，message 里逐条列出文件与字段。 */
export class ContentError extends Error {
  constructor(issues: Issue[]) {
    super(`内容校验失败，共 ${issues.length} 处：\n${formatIssues(issues)}`)
    this.name = 'ContentError'
    this.issues = issues
  }
  issues: Issue[]
}

export function formatIssues(issues: Issue[]): string {
  return issues.map((i) => `- ${i.file}: ${i.path || '(文件)'} ${i.message}`).join('\n')
}

export interface Loaded<T> {
  slug: string
  lang: Lang
  file: string
  frontmatter: T
  body: string
}

export interface Content {
  root: string
  works: Loaded<WorkFrontmatter>[]
  posts: Loaded<PostFrontmatter>[]
  pages: Record<string, Loaded<PageFrontmatter>>
}

/** 解析 `<slug>.<lang>.md(x)`。不合规的文件名返回 null。 */
export function parseContentFile(name: string): { slug: string; lang: Lang } | null {
  const m = /^(.+)\.(zh|en)\.(md|mdx)$/.exec(name)
  if (!m) return null
  return { slug: m[1], lang: m[2] as Lang }
}

function listFiles(dir: string): string[] {
  if (!fs.existsSync(dir)) return []
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    if (SKIP_PREFIXES.some((p) => e.name.startsWith(p))) return []
    const full = path.join(dir, e.name)
    if (e.isDirectory()) return []
    return [full]
  })
}

function loadDir<T>(
  root: string,
  dir: string,
  seen: Map<string, string>,
  schema: {
    safeParse: (
      v: unknown,
    ) =>
      | { success: true; data: T }
      | { success: false; error: { issues: { path: PropertyKey[]; message: string }[] } }
  },
): { items: Loaded<T>[]; issues: Issue[] } {
  const items: Loaded<T>[] = []
  const issues: Issue[] = []
  for (const file of listFiles(path.join(root, dir))) {
    const rel = path.relative(root, file)
    const parsed = parseContentFile(path.basename(file))
    if (!parsed) {
      issues.push({ file: rel, path: '', message: '文件名必须是 <slug>.<zh|en>.<md|mdx>' })
      continue
    }
    // 同一 slug 同一语言只能有一个文件，与 frontmatter 是否合规无关
    const key = `${dir}/${parsed.slug}.${parsed.lang}`
    const prev = seen.get(key)
    if (prev) issues.push({ file: rel, path: '', message: `与 ${prev} 的 slug 和语言重复` })
    seen.set(key, rel)

    let data: unknown
    let body: string
    try {
      ;({ data, content: body } = matter(fs.readFileSync(file, 'utf8')))
    } catch (error) {
      issues.push({
        file: rel,
        path: '(frontmatter)',
        message: `不是合法的 YAML：${(error as Error).message.split('\n')[0]}`,
      })
      continue
    }
    const result = schema.safeParse(data)
    if (!result.success) {
      for (const issue of result.error.issues) {
        issues.push({
          file: rel,
          path: issue.path.map(String).join('.') || '(frontmatter)',
          message: issue.message,
        })
      }
      continue
    }
    items.push({ slug: parsed.slug, lang: parsed.lang, file: rel, frontmatter: result.data, body })
  }
  return { items, issues }
}

/** 读取并校验整个 content 目录。任何一处不合规都会抛 ContentError。 */
export function loadContent(root: string): Content {
  const seen = new Map<string, string>()
  const works = loadDir<WorkFrontmatter>(root, 'works', seen, workFrontmatter)
  const posts = loadDir<PostFrontmatter>(root, 'posts', seen, postFrontmatter)
  const pages = loadDir<PageFrontmatter>(root, 'pages', seen, pageFrontmatter)
  const issues = [...works.issues, ...posts.issues, ...pages.issues]
  if (issues.length) throw new ContentError(issues)

  const pageMap: Record<string, Loaded<PageFrontmatter>> = {}
  for (const p of pages.items) pageMap[`${p.slug}.${p.lang}`] = p
  return { root, works: works.items, posts: posts.items, pages: pageMap }
}

// ---------- 查询 ----------

const byDateDesc = (a: { frontmatter: { date: string } }, b: { frontmatter: { date: string } }) =>
  Date.parse(b.frontmatter.date) - Date.parse(a.frontmatter.date)

/** 首页精选顺序：order 升序，其次日期倒序。 */
export function sortWorks(items: Loaded<WorkFrontmatter>[]): Loaded<WorkFrontmatter>[] {
  return [...items].sort((a, b) => a.frontmatter.order - b.frontmatter.order || byDateDesc(a, b))
}

export function sortPosts(items: Loaded<PostFrontmatter>[]): Loaded<PostFrontmatter>[] {
  return [...items].sort(byDateDesc)
}

export const worksIn = (c: Content, lang: Lang) => sortWorks(c.works.filter((w) => w.lang === lang))
export const postsIn = (c: Content, lang: Lang) => sortPosts(c.posts.filter((p) => p.lang === lang))
export const featuredWorks = (c: Content, lang: Lang, limit = 3) =>
  worksIn(c, lang)
    .filter((w) => w.frontmatter.featured)
    .slice(0, limit)
export const liveWorksWithSite = (c: Content, lang: Lang) =>
  worksIn(c, lang).filter((w) => w.frontmatter.status === 'live' && w.frontmatter.links.product)

export function findWork(c: Content, slug: string, lang: Lang) {
  return c.works.find((w) => w.slug === slug && w.lang === lang)
}
export function findPost(c: Content, slug: string, lang: Lang) {
  return c.posts.find((p) => p.slug === slug && p.lang === lang)
}
export function findPage(c: Content, slug: string, lang: Lang) {
  return c.pages[`${slug}.${lang}`]
}

/** 主导航：只列出有已发布内容的栏目。 */
export interface NavItem {
  href: string
  key: 'works' | 'posts' | 'about' | 'contact'
}
export function navItems(c: Content, lang: Lang): NavItem[] {
  const prefix = lang === DEFAULT_LANG ? '' : `/${lang}`
  const items: NavItem[] = []
  if (worksIn(c, lang).length) items.push({ href: `${prefix}/works/`, key: 'works' })
  if (postsIn(c, lang).length) items.push({ href: `${prefix}/posts/`, key: 'posts' })
  if (findPage(c, 'about', lang)) items.push({ href: `${prefix}/about/`, key: 'about' })
  if (findPage(c, 'contact', lang)) items.push({ href: `${prefix}/contact/`, key: 'contact' })
  return items
}

// ---------- 索引 ----------

export function workRecord(item: Loaded<WorkFrontmatter>): ContentRecord {
  const f = item.frontmatter
  const base = recordBase(item, 'works')
  return contentRecord.parse({
    ...base,
    role: f.role,
    stack: f.stack,
    results: f.results,
    status: f.status,
    links: f.links,
    download: f.download,
    featured: f.featured,
    order: f.order,
  })
}

export function postRecord(item: Loaded<PostFrontmatter>): ContentRecord {
  return contentRecord.parse({
    ...recordBase(item, 'posts'),
    type: 'post',
    source: item.frontmatter.source,
  })
}

function recordBase(
  item: Loaded<WorkFrontmatter> | Loaded<PostFrontmatter>,
  dir: 'works' | 'posts',
) {
  const href = hrefFor(item.lang, dir, item.slug)
  return {
    slug: item.slug,
    type: dir === 'works' ? ('work' as const) : ('post' as const),
    lang: item.lang,
    title: item.frontmatter.title,
    summary: item.frontmatter.summary,
    date: item.frontmatter.date,
    updated: item.frontmatter.updated,
    body: item.body,
    url: `${SITE_ORIGIN}${href}`,
  }
}

export function buildRecords(c: Content): { works: ContentRecord[]; posts: ContentRecord[] } {
  return {
    works: c.works.map(workRecord),
    posts: c.posts.map(postRecord),
  }
}

// ---------- 跨文件校验 ----------

const CASE_HEADINGS: Record<Lang, string[]> = {
  zh: ['问题', '本人角色', '技术方案', '可验证结果', '演示代码截图', '边界与不足'],
  en: [
    'Problem',
    'My Role',
    'Technical Approach',
    'Verifiable Results',
    'Demo, Code, Screenshots',
    'Limits and Shortcomings',
  ],
}

const normalizeHeading = (s: string) => s.toLowerCase().replace(/[\s/、,，·.。:：\-–—_()（）]/g, '')

export function h2s(body: string): string[] {
  return body
    .split('\n')
    .filter((l) => l.startsWith('## '))
    .map((l) => l.slice(3).trim())
}

/** 案例正文的前六个二级标题必须是六段结构。 */
export function checkCaseHeadings(item: Loaded<WorkFrontmatter>): Issue[] {
  const expected = CASE_HEADINGS[item.lang]
  const found = h2s(item.body).slice(0, 6).map(normalizeHeading)
  if (expected.every((h, i) => found[i] === normalizeHeading(h))) return []
  return [
    {
      file: item.file,
      path: '(正文)',
      message: `二级标题必须是这六个且按顺序：${expected.join(' / ')}；实际：${h2s(item.body).slice(0, 6).join(' / ') || '(没有)'}`,
    },
  ]
}

const INTERNAL_LINK = /\/(?:en\/)?(works|posts)\/([^/\s)#'"]+)/g

/** 站内链接必须指向存在的 slug（任意语言）。 */
export function checkInternalLinks(c: Content): Issue[] {
  const issues: Issue[] = []
  const known = {
    works: new Set(c.works.map((w) => w.slug)),
    posts: new Set(c.posts.map((p) => p.slug)),
  }
  for (const item of [...c.works, ...c.posts, ...Object.values(c.pages)]) {
    for (const m of item.body.matchAll(INTERNAL_LINK)) {
      const [, dir, slug] = m
      if (!known[dir as keyof typeof known].has(slug)) {
        issues.push({
          file: item.file,
          path: '(正文)',
          message: `链接到不存在的 ${dir} slug: ${slug}`,
        })
      }
    }
  }
  return issues
}

/** 生成公开索引之前的全部校验。 */
export function validateContent(c: Content): void {
  const issues = [...c.works.flatMap(checkCaseHeadings), ...checkInternalLinks(c)]
  if (issues.length) throw new ContentError(issues)
}
