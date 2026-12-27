import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import {
  buildRecords,
  ContentError,
  checkInternalLinks,
  checkLibraryRights,
  featuredWorks,
  libraryIn,
  loadContent,
  navItems,
  postsIn,
  sortPosts,
  topicsOf,
  validateContent,
  worksIn,
} from './content'
import { staticSlugs } from './site'

// 在临时目录里搭一个 content/，每个用例自己决定放哪些文件
const roots: string[] = []
afterEach(() => {
  for (const r of roots.splice(0)) fs.rmSync(r, { recursive: true, force: true })
})

function fixture(files: Record<string, string>): string {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'lumiq-content-'))
  roots.push(root)
  for (const [name, body] of Object.entries(files)) {
    const file = path.join(root, name)
    fs.mkdirSync(path.dirname(file), { recursive: true })
    fs.writeFileSync(file, body)
  }
  return root
}

const HEADINGS = {
  zh: ['问题', '本人角色', '技术方案', '可验证结果', '演示 / 代码 / 截图', '边界与不足'],
  en: [
    'Problem',
    'My Role',
    'Technical Approach',
    'Verifiable Results',
    'Demo, Code, Screenshots',
    'Limits and Shortcomings',
  ],
}
const caseBody = (lang: 'zh' | 'en') => HEADINGS[lang].map((h) => `## ${h}\n\n正文。`).join('\n\n')

const work = (
  slug: string,
  lang: 'zh' | 'en',
  extra = '',
  date = '2026-03-01',
): Record<string, string> => ({
  [`works/${slug}.${lang}.mdx`]: `---\ntitle: ${slug} ${lang}\nsummary: 摘要\nrole: 独立开发\ndate: ${date}\nstatus: live\n${extra}\n---\n\n${caseBody(lang)}`,
})
const post = (
  slug: string,
  lang: 'zh' | 'en',
  date = '2026-02-01',
  body = '正文',
): Record<string, string> => ({
  [`posts/${slug}.${lang}.md`]: `---\ntitle: 文章 ${slug}\nsummary: 摘要\ndate: ${date}\n---\n\n${body}`,
})

describe('loadContent', () => {
  it('读取全部内容并按语言区分', () => {
    const root = fixture({ ...work('a', 'zh'), ...work('a', 'en'), ...post('p', 'zh') })
    const c = loadContent(root)
    expect(c.works.map((w) => w.lang).sort()).toEqual(['en', 'zh'])
    expect(postsIn(c, 'zh')).toHaveLength(1)
    expect(postsIn(c, 'en')).toHaveLength(0)
  })

  it('下划线开头的文件不发布', () => {
    const root = fixture({ ...work('a', 'zh'), ...work('draft', 'zh'), 'media/cover.png': 'x' })
    // 模板目录与草稿目录
    fs.renameSync(path.join(root, 'works/draft.zh.mdx'), path.join(root, 'works/_draft.zh.mdx'))
    const c = loadContent(root)
    expect(c.works.map((w) => w.slug)).toEqual(['a'])
  })

  it('缺少必填字段时报出文件路径与字段名', () => {
    const root = fixture({
      'works/bad.zh.mdx': '---\nsummary: 没有标题\nrole: x\ndate: 2026-01-01\nstatus: live\n---\n',
    })
    expect(() => loadContent(root)).toThrowError(ContentError)
    try {
      loadContent(root)
    } catch (e) {
      const msg = (e as Error).message
      expect(msg).toContain('works/bad.zh.mdx')
      expect(msg).toContain('title')
    }
  })

  it('日期不合法时失败并指出文件', () => {
    const root = fixture({
      'works/bad.zh.mdx': '---\ntitle: a\nsummary: b\nrole: c\ndate: 去年\nstatus: live\n---\n',
    })
    expect(() => loadContent(root)).toThrowError(/works\/bad\.zh\.mdx.*date/)
  })

  it('文件名不合规时失败', () => {
    const root = fixture({ 'works/cangji.mdx': '---\ntitle: a\n---\n' })
    expect(() => loadContent(root)).toThrowError(/cangji\.mdx.*文件名/)
  })

  it('同一 slug 同一语言出现两次时失败，并列出两个文件', () => {
    const root = fixture({ ...work('a', 'zh'), 'works/a.zh.md': '---\ntitle: a\n---\n' })
    expect(() => loadContent(root)).toThrowError(/重复/)
    expect(() => loadContent(root)).toThrowError(/a\.zh\.mdx/)
  })
})

describe('案例六段结构', () => {
  it('六个二级标题齐全且按顺序时通过', () => {
    validateContent(loadContent(fixture(work('a', 'zh'))))
  })

  it('缺少"边界与不足"时失败，并列出要求的六个标题', () => {
    const files = work('a', 'zh')
    const name = Object.keys(files)[0]
    files[name] = files[name].replace('## 边界与不足\n\n正文。', '')
    try {
      validateContent(loadContent(fixture(files)))
      throw new Error('should have thrown')
    } catch (e) {
      expect(e).toBeInstanceOf(ContentError)
      expect((e as Error).message).toContain('边界与不足')
      expect((e as Error).message).toContain(name)
    }
  })

  it('英文版同样校验，标题里的逗号和空格不影响匹配', () => {
    validateContent(loadContent(fixture(work('a', 'en'))))
    const files = work('b', 'en')
    const name = Object.keys(files)[0]
    files[name] = files[name].replace('## My Role', '## Something else')
    expect(() => validateContent(loadContent(fixture(files)))).toThrowError(/My Role/)
  })
})

describe('站内引用', () => {
  it('链接到存在的 slug 时通过，任意语言都算存在', () => {
    validateContent(
      loadContent(
        fixture({ ...work('a', 'zh'), ...post('p', 'zh', undefined, '见 [案例](/works/a/)') }),
      ),
    )
  })

  it('链接到不存在的 slug 时失败并指出所在文件', () => {
    const root = fixture({
      ...work('a', 'zh'),
      ...post('p', 'zh', undefined, '见 [案例](/en/works/nope/)'),
    })
    const issues = checkInternalLinks(loadContent(root))
    expect(issues).toHaveLength(1)
    expect(issues[0].file).toBe('posts/p.zh.md')
    expect(issues[0].message).toContain('nope')
  })
})

describe('公开索引', () => {
  it('记录数等于已发布文件数，双语作品的 slug 相同、语言不同', () => {
    const root = fixture({ ...work('a', 'zh'), ...work('a', 'en'), ...post('p', 'zh') })
    const c = loadContent(root)
    validateContent(c)
    const r = buildRecords(c)
    expect(r.works.length + r.posts.length).toBe(3)
    expect(r.works.map((w) => [w.slug, w.lang]).sort()).toEqual([
      ['a', 'en'],
      ['a', 'zh'],
    ])
    expect(r.works[0].url).toMatch(/^https:\/\/www\.lumiq\.top\/(en\/)?works\/a\/$/)
    expect(r.works[0].body).toContain('## ')
  })

  it('没有英文版本的内容不进英文索引', () => {
    const c = loadContent(fixture(post('p', 'zh')))
    validateContent(c)
    expect(buildRecords(c).posts.map((p) => p.lang)).toEqual(['zh'])
  })
})

describe('选择与排序', () => {
  it('精选案例最多三个，不足时不补位', () => {
    const mk = (slug: string, featured: boolean) => work(slug, 'zh', `featured: ${featured}`)
    const two = loadContent(fixture({ ...mk('a', true), ...mk('b', true), ...mk('c', false) }))
    expect(
      featuredWorks(two, 'zh')
        .map((w) => w.slug)
        .sort(),
    ).toEqual(['a', 'b'])

    const five = loadContent(
      fixture({
        ...mk('a', true),
        ...mk('b', true),
        ...mk('c', true),
        ...mk('d', true),
        ...mk('e', false),
      }),
    )
    expect(featuredWorks(five, 'zh')).toHaveLength(3)
    expect(featuredWorks(five, 'zh').every((w) => w.frontmatter.featured)).toBe(true)
  })

  it('文章按发布日期倒序', () => {
    const c = loadContent(
      fixture({
        ...post('old', 'zh', '2025-01-01'),
        ...post('new', 'zh', '2027-01-01'),
        ...post('mid', 'zh', '2026-01-01'),
      }),
    )
    expect(sortPosts(c.posts).map((p) => p.slug)).toEqual(['new', 'mid', 'old'])
  })

  it('作品先按 order 再按日期倒序', () => {
    const c = loadContent(
      fixture({
        ...work('b', 'zh', 'order: 1'),
        ...work('a', 'zh', 'order: 0'),
        ...work('c', 'zh', 'order: 1', '2027-01-01'),
      }),
    )
    expect(worksIn(c, 'zh').map((w) => w.slug)).toEqual(['a', 'c', 'b'])
  })
})

describe('导航与路由', () => {
  it('导航只列出有已发布内容的栏目', () => {
    const onlyPosts = loadContent(fixture(post('p', 'zh')))
    expect(navItems(onlyPosts, 'zh').map((n) => n.key)).toEqual(['posts', 'search'])

    const full = loadContent(
      fixture({ ...work('a', 'zh'), 'pages/about.zh.mdx': '---\ntitle: 关于\n---\n' }),
    )
    expect(navItems(full, 'zh').map((n) => n.href)).toEqual(['/works/', '/about/', '/search/'])
  })

  it('某语言下没有内容的动态路由用占位 slug，避免静态导出报错', () => {
    const c = loadContent(fixture(work('a', 'zh')))
    expect(staticSlugs(c, 'en', 'works')).toEqual([{ slug: '_' }])
    expect(staticSlugs(c, 'zh', 'works')).toEqual([{ slug: 'a' }])
  })
})

// ---------- 文库 ----------

// extra 里给了 rights、publishAs 或 added 时就不再输出对应的默认值，避免 YAML 重复键
const entry = (slug: string, extra = '', body = '## 摘要\n\n内容。'): Record<string, string> => ({
  [`library/${slug}.zh.mdx`]: `---\ntitle: 标题 ${slug}\noriginalTitle: Original ${slug}\nauthor: 作者\nurl: https://example.com/${slug}\nsourceKind: article\noriginalLang: en\n${['rights: summary-only', 'publishAs: summary', 'added: 2026-12-20'].filter((d) => !extra.includes(`${d.slice(0, d.indexOf(':'))}:`)).join('\n')}\n${extra}\nstatus: reading\n---\n\n${body}`,
})
describe('文库内容', () => {
  it('读取文库条目并按收录日期倒序', () => {
    const c = loadContent(
      fixture({ ...entry('old', 'added: 2026-01-01'), ...entry('new', 'added: 2026-12-26') }),
    )
    expect(libraryIn(c, 'zh').map((l) => l.slug)).toEqual(['new', 'old'])
    expect(libraryIn(c, 'en')).toEqual([])
  })

  it('汇总主题并去重排序', () => {
    const c = loadContent(
      fixture({ ...entry('a', 'topics: [Agent, RAG]'), ...entry('b', 'topics: [RAG]') }),
    )
    expect(topicsOf(c, 'zh')).toEqual(['Agent', 'RAG'])
  })

  it('缺少作者时失败并指出文件与字段', () => {
    const files = entry('a')
    const name = Object.keys(files)[0]
    files[name] = files[name].replace('author: 作者\n', '')
    expect(() => loadContent(fixture(files))).toThrowError(/library\/a\.zh\.mdx.*author/)
  })

  it('文库进入导航，但没有条目时不出现', () => {
    expect(navItems(loadContent(fixture(work('a', 'zh'))), 'zh').map((n) => n.key)).not.toContain(
      'library',
    )
    const withLib = loadContent(fixture(entry('a')))
    expect(navItems(withLib, 'zh').map((n) => n.key)).toEqual(['library', 'search'])
  })

  it('文库记录进入公开索引，带作者、原文链接和主题', () => {
    const c = loadContent(fixture(entry('a', 'topics: [Agent]')))
    validateContent(c)
    const [rec] = buildRecords(c).library
    expect(rec).toMatchObject({
      type: 'library',
      lang: 'zh',
      author: '作者',
      sourceUrl: 'https://example.com/a',
      topics: ['Agent'],
      url: 'https://www.lumiq.top/library/a/',
    })
  })
})

describe('全文译文必须有权利说明', () => {
  const full = (slug: string, rights: string, note: string) =>
    entry(slug, `rights: ${rights}\nrightsNote: "${note}"\npublishAs: full`)

  it('已获授权且写了说明时通过', () => {
    expect(
      loadContent(fixture(full('a', 'licensed', '作者邮件同意'))) &&
        checkLibraryRights(loadContent(fixture(full('a', 'licensed', '作者邮件同意'))).library[0]),
    ).toEqual([])
  })

  it('未获授权的署名转载如实写了说明时通过', () => {
    const c = loadContent(fixture(full('a', 'unlicensed', '著作权归原作者')))
    expect(checkLibraryRights(c.library[0])).toEqual([])
    expect(() => validateContent(c)).not.toThrow()
  })

  it('未获授权却没有写说明时失败', () => {
    const c = loadContent(fixture(full('a', 'unlicensed', '')))
    expect(checkLibraryRights(c.library[0])[0].message).toContain('rightsNote')
  })

  it('权利类型是仅摘要却发布全文时失败，并指出字段', () => {
    const c = loadContent(fixture(full('a', 'summary-only', '')))
    const issues = checkLibraryRights(c.library[0])
    expect(issues).toHaveLength(1)
    expect(issues[0].file).toBe('library/a.zh.mdx')
    expect(issues[0].message).toContain('summary-only')
    expect(() => validateContent(c)).toThrowError(ContentError)
  })

  it('写了授权但没有填说明时失败', () => {
    const c = loadContent(fixture(full('a', 'licensed', '')))
    expect(checkLibraryRights(c.library[0])[0].message).toContain('rightsNote')
  })

  it('摘要形式不需要授权', () => {
    const c = loadContent(fixture(entry('a', 'rights: summary-only\npublishAs: summary')))
    expect(checkLibraryRights(c.library[0])).toEqual([])
    expect(() => validateContent(c)).not.toThrow()
  })
})

describe('文库的站内引用', () => {
  it('文章可以链接到存在的文库条目', () => {
    const c = loadContent(
      fixture({
        ...work('a', 'zh'),
        ...entry('src'),
        ...post('p', 'zh', undefined, '见 [条目](/library/src/)'),
      }),
    )
    expect(checkInternalLinks(c)).toEqual([])
  })

  it('链接到不存在的文库 slug 时失败并指出所在文件', () => {
    const c = loadContent(
      fixture({
        ...work('a', 'zh'),
        ...entry('src'),
        ...post('p', 'zh', undefined, '见 [条目](/library/nope/)'),
      }),
    )
    const issues = checkInternalLinks(c)
    expect(issues).toHaveLength(1)
    expect(issues[0].file).toBe('posts/p.zh.md')
  })
})
