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

export const CONTENT_TYPES = ['work', 'post'] as const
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
})
export type ContentRecord = z.infer<typeof contentRecord>

export const SITE_ORIGIN = 'https://www.lumiq.top'
