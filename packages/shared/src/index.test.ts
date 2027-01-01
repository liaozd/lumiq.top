import { describe, expect, it } from 'vitest'
import { contentRecord, libraryFrontmatter, pageFrontmatter, workFrontmatter } from './index'

const work = {
  title: '仓记',
  summary: 'AI 持仓顾问',
  role: '独立开发',
  date: '2026-07-16',
  status: 'live',
}

describe('workFrontmatter', () => {
  it('接受最小合法输入并填上默认值', () => {
    const r = workFrontmatter.parse(work)
    expect(r.stack).toEqual([])
    expect(r.featured).toBe(false)
    expect(r.links).toEqual({})
  })

  it('接受 YAML 解析出的 Date', () => {
    expect(workFrontmatter.parse({ ...work, date: new Date('2026-07-16T00:00:00Z') }).date).toBe(
      '2026-07-16',
    )
  })

  it('拒绝缺少标题的输入并指出字段', () => {
    const r = workFrontmatter.safeParse({ ...work, title: undefined })
    expect(r.success).toBe(false)
    if (!r.success) expect(r.error.issues[0].path).toEqual(['title'])
  })

  it('拒绝未知状态和不合法的链接', () => {
    expect(workFrontmatter.safeParse({ ...work, status: 'sold' }).success).toBe(false)
    expect(workFrontmatter.safeParse({ ...work, links: { product: 'not-a-url' } }).success).toBe(
      false,
    )
  })
})

describe('pageFrontmatter', () => {
  it('接受标题并默认空摘要', () => {
    expect(pageFrontmatter.parse({ title: '关于' })).toEqual({ title: '关于', summary: '' })
  })

  it('拒绝缺少标题', () => {
    expect(pageFrontmatter.safeParse({ summary: 's' }).success).toBe(false)
  })
})

describe('contentRecord', () => {
  it('索引记录必须带 slug、类型、语言、标题、摘要、日期、正文和地址', () => {
    const base = {
      slug: 'a',
      type: 'work',
      lang: 'zh',
      title: 't',
      summary: 's',
      date: '2026-01-01',
      body: '',
      url: 'https://www.lumiq.top/works/a/',
    }
    expect(contentRecord.safeParse(base).success).toBe(true)
    for (const key of ['slug', 'type', 'lang', 'title', 'summary', 'date', 'body', 'url']) {
      const rest: Record<string, unknown> = { ...base }
      delete rest[key]
      expect(contentRecord.safeParse(rest).success, key).toBe(false)
    }
  })

  it('文库记录带类型 library', () => {
    const base = {
      slug: 'a',
      type: 'library',
      lang: 'zh',
      title: 't',
      summary: '',
      date: '2026-01-01',
      body: '',
      url: 'https://www.lumiq.top/library/a/',
    }
    expect(
      contentRecord.safeParse({ ...base, author: 'x', sourceUrl: 'https://e.com/a', topics: ['t'] })
        .success,
    ).toBe(true)
  })
})

describe('libraryFrontmatter', () => {
  const entry = {
    title: '中文标题',
    originalTitle: 'Original',
    author: '作者',
    url: 'https://example.com/original',
    sourceKind: 'article',
    originalLang: 'en',
    rights: 'summary-only',
    publishAs: 'summary',
    added: '2026-12-26',
    status: 'reading',
  }

  it('接受合法输入并填上默认值', () => {
    const r = libraryFrontmatter.parse(entry)
    expect(r.topics).toEqual([])
    expect(r.rightsNote).toBe('')
  })

  it('缺少作者或原文链接时失败并指出字段', () => {
    for (const key of ['author', 'url'] as const) {
      const r = libraryFrontmatter.safeParse({ ...entry, [key]: undefined })
      expect(r.success).toBe(false)
      if (!r.success) expect(r.error.issues[0].path).toEqual([key])
    }
  })

  it('原文链接必须是合法地址', () => {
    expect(libraryFrontmatter.safeParse({ ...entry, url: 'not-a-url' }).success).toBe(false)
  })

  it('全文译文可以是未获授权的署名转载', () => {
    const r = libraryFrontmatter.safeParse({
      ...entry,
      rights: 'unlicensed',
      rightsNote: '著作权归原作者',
      publishAs: 'full',
    })
    expect(r.success).toBe(true)
  })
})
