/**
 * 站内搜索：构建时生成倒排索引，浏览器端查询。
 * 这个模块不碰文件系统，构建脚本和客户端组件共用同一套切分规则。
 */

export type SearchType = 'work' | 'post' | 'library'
export type SearchLang = 'zh' | 'en'

export interface SearchDoc {
  id: string
  type: SearchType
  lang: SearchLang
  title: string
  summary: string
  url: string
}

/** 倒排表：词 -> [文档下标, 权重, 文档下标, 权重, ...]，用扁平数组省体积。 */
export type InvertedIndex = Record<string, number[]>

export interface SearchIndex {
  docs: SearchDoc[]
  index: InvertedIndex
}

export interface SearchInput {
  id: string
  type: SearchType
  lang: SearchLang
  title: string
  summary: string
  body: string
  url: string
}

export interface SearchHit extends SearchDoc {
  score: number
}

/** 搜索索引 gzip 后的体积上限。 */
export const SEARCH_INDEX_MAX_GZIP_BYTES = 300 * 1024

/** 正文只收录开头这么多字符，控制索引体积。 */
export const BODY_LIMIT = 2000

const TITLE_WEIGHT = 5
const SUMMARY_WEIGHT = 3
const BODY_WEIGHT = 1

const CJK = /[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]/
const WORD = /[a-z0-9_]/

/**
 * 切分：连续的 CJK 字符按二元切分（"知识库" -> 知识 / 识库），英文和数字按小写单词。
 * 只有一个 CJK 字符时它自己就是一个词，查询端对此做标题子串兜底。
 */
export function tokenize(text: string): string[] {
  const out: string[] = []
  const lower = text.toLowerCase()
  let run = ''
  let kind: 'cjk' | 'word' | null = null

  const flush = () => {
    if (!run) return
    if (kind === 'word') {
      out.push(run)
    } else if (run.length === 1) {
      out.push(run)
    } else {
      for (let i = 0; i < run.length - 1; i++) out.push(run.slice(i, i + 2))
    }
    run = ''
  }

  for (const ch of lower) {
    const next: 'cjk' | 'word' | null = CJK.test(ch) ? 'cjk' : WORD.test(ch) ? 'word' : null
    if (next !== kind) {
      flush()
      kind = next
    }
    if (next) run += ch
  }
  flush()
  return out
}

/** 去掉 Markdown 标记，只留文字。不追求完美，够搜索用。 */
export function stripMarkdown(src: string): string {
  return src
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/!\[[^\]]*\]\([^)]*\)/g, ' ')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/<[^>]+>/g, ' ')
    .replace(/[#>*_~|-]{1,}/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function addTerms(index: InvertedIndex, docIdx: number, tokens: string[], weight: number) {
  for (const t of tokens) {
    let list = index[t]
    if (!list) {
      list = []
      index[t] = list
    }
    let found = false
    for (let i = 0; i < list.length; i += 2) {
      if (list[i] === docIdx) {
        list[i + 1] += weight
        found = true
        break
      }
    }
    if (!found) list.push(docIdx, weight)
  }
}

export function buildSearchIndex(inputs: SearchInput[]): SearchIndex {
  const index: InvertedIndex = {}
  const docs: SearchDoc[] = []
  inputs.forEach((input, docIdx) => {
    docs.push({
      id: input.id,
      type: input.type,
      lang: input.lang,
      title: input.title,
      summary: input.summary,
      url: input.url,
    })
    const body = stripMarkdown(input.body).slice(0, BODY_LIMIT)
    addTerms(index, docIdx, tokenize(input.title), TITLE_WEIGHT)
    addTerms(index, docIdx, tokenize(input.summary), SUMMARY_WEIGHT)
    addTerms(index, docIdx, tokenize(body), BODY_WEIGHT)
  })
  return { docs, index }
}

/** 查询。结果只含指定语言的内容，按得分倒序。 */
export function query(index: SearchIndex, q: string, lang: SearchLang, limit = 20): SearchHit[] {
  const terms = tokenize(q)
  if (terms.length === 0) return []

  const scores = new Map<number, number>()
  const add = (docIdx: number, s: number) => scores.set(docIdx, (scores.get(docIdx) ?? 0) + s)

  for (const term of terms) {
    const list = index.index[term]
    if (list) {
      for (let i = 0; i < list.length; i += 2) add(list[i], list[i + 1])
      continue
    }
    // 单个 CJK 字符没有进倒排表之外的组合时，退化为标题子串匹配
    if (term.length === 1) {
      index.docs.forEach((d, i) => {
        if (d.title.includes(term)) add(i, TITLE_WEIGHT)
      })
    }
  }

  return [...scores.entries()]
    .filter(([i]) => index.docs[i].lang === lang)
    .map(([i, score]) => ({ ...index.docs[i], score }))
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
}
