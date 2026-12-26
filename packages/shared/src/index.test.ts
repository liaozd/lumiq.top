import { describe, expect, it } from 'vitest'
import { contentRecord, pageFrontmatter, postFrontmatter, workFrontmatter } from './index'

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

describe('postFrontmatter 与 pageFrontmatter', () => {
  it('文章的 source 默认为空，且每条必须有合法地址', () => {
    expect(postFrontmatter.parse({ title: 'a', summary: 'b', date: '2026-01-01' }).source).toEqual(
      [],
    )
    expect(
      postFrontmatter.safeParse({
        title: 'a',
        summary: 'b',
        date: '2026-01-01',
        source: [{ title: 'x', url: 'bad' }],
      }).success,
    ).toBe(false)
  })

  it('联系页的邮箱必须是合法邮箱', () => {
    expect(pageFrontmatter.safeParse({ title: '联系', email: 'nope' }).success).toBe(false)
  })
})

describe('contentRecord', () => {
  it('索引记录必须带 slug、类型、语言、标题、摘要、日期、正文和地址', () => {
    const base = {
      slug: 'a',
      type: 'post',
      lang: 'zh',
      title: 't',
      summary: 's',
      date: '2026-01-01',
      body: '',
      url: 'https://www.lumiq.top/posts/a/',
    }
    expect(contentRecord.safeParse(base).success).toBe(true)
    for (const key of ['slug', 'type', 'lang', 'title', 'summary', 'date', 'body', 'url']) {
      const rest: Record<string, unknown> = { ...base }
      delete rest[key]
      expect(contentRecord.safeParse(rest).success, key).toBe(false)
    }
  })
})
