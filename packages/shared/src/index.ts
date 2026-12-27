import { z } from 'zod'

export const LANGS = ['zh', 'en'] as const
export type Lang = (typeof LANGS)[number]

export const DEFAULT_LANG: Lang = 'zh'

/** 作品状态：在线 / 已归档 / 仅演示 */
export const WORK_STATUS = ['live', 'archived', 'demo'] as const
export type WorkStatus = (typeof WORK_STATUS)[number]

/** YYYY-MM-DD。YAML 会把裸日期解析成 Date，所以两种输入都接受，统一输出字符串。 */
const isoDate = z
  .union([z.string(), z.date()])
  .transform((v) => {
    const d = new Date(v)
    return Number.isNaN(d.getTime()) ? String(v) : d.toISOString().slice(0, 10)
  })
  .refine((v) => /^\d{4}-\d{2}-\d{2}$/.test(v) && !Number.isNaN(Date.parse(v)), {
    message: '日期必须是 YYYY-MM-DD',
  })

/**
 * 作品案例的 frontmatter。
 * `product` 存在时案例页只外链；不存在而 `download` 存在时案例页提供下载入口。
 */
export const workFrontmatter = z.object({
  title: z.string().min(1),
  summary: z.string().min(1),
  role: z.string().min(1),
  date: isoDate,
  updated: isoDate.optional(),
  stack: z.array(z.string()).default([]),
  results: z.array(z.string()).default([]),
  status: z.enum(WORK_STATUS),
  links: z
    .object({
      product: z.url().optional(),
      repo: z.url().optional(),
      video: z.url().optional(),
    })
    .default({}),
  download: z.string().optional(),
  featured: z.boolean().default(false),
  order: z.number().int().default(0),
})
export type WorkFrontmatter = z.infer<typeof workFrontmatter>

export const postFrontmatter = z.object({
  title: z.string().min(1),
  summary: z.string().min(1),
  date: isoDate,
  updated: isoDate.optional(),
  source: z.array(z.object({ title: z.string(), url: z.url() })).default([]),
})
export type PostFrontmatter = z.infer<typeof postFrontmatter>

/** 关于、联系这类单页。联系页的 `email` 是页面唯一的必填联系渠道。 */
export const pageFrontmatter = z.object({
  title: z.string().min(1),
  summary: z.string().default(''),
  email: z.email().optional(),
})
export type PageFrontmatter = z.infer<typeof pageFrontmatter>

/** 文库条目的来源类型 */
export const LIBRARY_SOURCE_KINDS = ['article', 'paper', 'video', 'talk', 'book', 'other'] as const
export type LibrarySourceKind = (typeof LIBRARY_SOURCE_KINDS)[number]

/** 权利类型：已获授权 / 公有领域 / 仅摘要与引用 / 未获授权的署名转载 */
export const LIBRARY_RIGHTS = ['licensed', 'public-domain', 'summary-only', 'unlicensed'] as const
export type LibraryRights = (typeof LIBRARY_RIGHTS)[number]

/** 发布形式：全文译文 / 摘要 / 只有批注 */
export const LIBRARY_PUBLISH_AS = ['full', 'summary', 'notes'] as const
export type LibraryPublishAs = (typeof LIBRARY_PUBLISH_AS)[number]

/** 阅读状态：想读 / 在读 / 读完 */
export const LIBRARY_READING_STATUS = ['want', 'reading', 'done'] as const
export type LibraryReadingStatus = (typeof LIBRARY_READING_STATUS)[number]

/**
 * 文库条目的 frontmatter。一个来源一个文件。
 * `publishAs` 为 full 时 `rights` 不能是 summary-only，并且必须填写 `rightsNote`（授权凭据，或者未获授权的如实说明），这条由内容层校验。
 */
export const libraryFrontmatter = z.object({
  title: z.string().min(1),
  originalTitle: z.string().min(1),
  author: z.string().min(1),
  url: z.url(),
  sourceKind: z.enum(LIBRARY_SOURCE_KINDS),
  publishedAt: isoDate.optional(),
  originalLang: z.string().min(1),
  rights: z.enum(LIBRARY_RIGHTS),
  rightsNote: z.string().default(''),
  publishAs: z.enum(LIBRARY_PUBLISH_AS),
  translationNote: z.string().default(''),
  added: isoDate,
  status: z.enum(LIBRARY_READING_STATUS),
  topics: z.array(z.string()).default([]),
})
export type LibraryFrontmatter = z.infer<typeof libraryFrontmatter>

export const CONTENT_TYPES = ['work', 'post', 'library'] as const
export type ContentType = (typeof CONTENT_TYPES)[number]

/** 公开索引中的一条记录，见 content-pipeline spec。 */
export const contentRecord = z.object({
  slug: z.string(),
  type: z.enum(CONTENT_TYPES),
  lang: z.enum(LANGS),
  title: z.string(),
  summary: z.string(),
  date: z.string(),
  updated: z.string().optional(),
  body: z.string(),
  url: z.string(),
  // 作品专有的字段，文章为 undefined
  role: z.string().optional(),
  stack: z.array(z.string()).optional(),
  results: z.array(z.string()).optional(),
  status: z.enum(WORK_STATUS).optional(),
  links: z
    .object({
      product: z.url().optional(),
      repo: z.url().optional(),
      video: z.url().optional(),
    })
    .optional(),
  download: z.string().optional(),
  featured: z.boolean().optional(),
  order: z.number().int().optional(),
  source: z.array(z.object({ title: z.string(), url: z.string() })).optional(),
  // 文库专有的字段，其他类型为 undefined
  author: z.string().optional(),
  sourceUrl: z.url().optional(),
  topics: z.array(z.string()).optional(),
  readingStatus: z.enum(LIBRARY_READING_STATUS).optional(),
})
export type ContentRecord = z.infer<typeof contentRecord>

export const SITE_ORIGIN = 'https://www.lumiq.top'
