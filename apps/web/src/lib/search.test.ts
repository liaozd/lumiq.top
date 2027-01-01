import { describe, expect, it } from 'vitest'
import { buildSearchIndex, query, type SearchInput, stripMarkdown, tokenize } from './search'

const doc = (
  id: string,
  title: string,
  body: string,
  lang: 'zh' | 'en' = 'zh',
  summary = '',
): SearchInput => ({
  id,
  type: 'library',
  lang,
  title,
  summary,
  body,
  url: `/${id}/`,
})

describe('tokenize', () => {
  it('中文按二元切分，单个汉字单独成词', () => {
    expect(tokenize('知识库')).toEqual(['知识', '识库'])
    expect(tokenize('猫')).toEqual(['猫'])
  })

  it('英文和数字按小写单词，标点被丢弃', () => {
    expect(tokenize('Hello, World 2026!')).toEqual(['hello', 'world', '2026'])
  })

  it('中英混排', () => {
    expect(tokenize('用 LangGraph 做 Agent 编排')).toEqual([
      '用',
      'langgraph',
      '做',
      'agent',
      '编排',
    ])
  })
})

describe('stripMarkdown', () => {
  it('去掉标题、链接、强调和代码块，只留文字', () => {
    const src = '## 标题\n\n这是 [链接文字](https://x.y) 和 **强调**。\n\n```\ncode\n```\n'
    expect(stripMarkdown(src)).toBe('标题 这是 链接文字 和 强调 。')
  })
})

describe('buildSearchIndex 与 query', () => {
  const index = buildSearchIndex([
    doc('a', '可溯源的问答 Agent', '答案必须带引用，否则拒答。'),
    doc('b', 'CPU 上的 Whisper 提速', 'beam 从 5 降到 1。'),
    doc('c', 'Citation-grounded agent', 'Every answer carries a citation.', 'en'),
  ])

  it('文档数等于输入数', () => {
    expect(index.docs).toHaveLength(3)
  })

  it('中文词语命中包含连续两个字的页面', () => {
    expect(query(index, '引用', 'zh').map((h) => h.id)).toEqual(['a'])
    expect(query(index, '溯源', 'zh').map((h) => h.id)).toEqual(['a'])
  })

  it('标题命中的权重高于正文命中', () => {
    const mixed = buildSearchIndex([
      doc('x', '别的标题', 'Whisper 在正文里'),
      doc('y', 'Whisper 提速', '没有那个词'),
    ])
    expect(query(mixed, 'whisper', 'zh').map((h) => h.id)).toEqual(['y', 'x'])
  })

  it('英文不区分大小写', () => {
    expect(query(index, 'CITATION', 'en').map((h) => h.id)).toEqual(['c'])
    expect(query(index, 'citation', 'en').map((h) => h.id)).toEqual(['c'])
  })

  it('结果只含指定语言', () => {
    expect(query(index, 'agent', 'en').map((h) => h.id)).toEqual(['c'])
    expect(query(index, 'agent', 'zh').map((h) => h.id)).toEqual(['a'])
  })

  it('单个汉字退化为标题子串匹配', () => {
    expect(query(index, '猫', 'zh')).toEqual([])
    expect(query(index, '源', 'zh').map((h) => h.id)).toEqual(['a'])
  })

  it('没有匹配或空查询时返回空', () => {
    expect(query(index, '量子纠缠', 'zh')).toEqual([])
    expect(query(index, '  ', 'zh')).toEqual([])
  })

  it('正文超过收录长度时只索引开头', () => {
    const long = buildSearchIndex([doc('l', '长文', `${'开头'.repeat(1000)}结尾独有的词`)])
    expect(query(long, '独有', 'zh')).toEqual([])
    expect(query(long, '开头', 'zh').map((h) => h.id)).toEqual(['l'])
  })
})
