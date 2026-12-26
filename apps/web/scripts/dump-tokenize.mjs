// 把 TS 侧 tokenize 的输出固化成夹具，Python 侧的测试据此断言两边切分一致。
// 改了 src/lib/search.ts 的 tokenize 之后重跑：pnpm --filter @lumiq/web exec tsx scripts/dump-tokenize.mjs
import fs from 'node:fs'
import { tokenize } from '../src/lib/search.ts'

const samples = [
  '知识库',
  '猫',
  'Hello, World 2026!',
  '用 LangGraph 做 Agent 编排',
  'RAG 与 pgvector：为什么在百万级以内不单独上向量库',
  'PostFlow v0.1（macOS / Windows）',
  '可溯源的问答 Agent，引用校验不过就拒答。',
  '',
  '   ',
  '１２３ ＡＢＣ',
  '颜文字(＾▽＾)与 Emoji 🚀',
  ' 日本語のテキスト ひらがな カタカナ 漢字',
  "don't stop-me_now",
  'a1b2_c3',
]
fs.writeFileSync(
  new URL(`../../api/tests/fixtures/tokenize.json`, import.meta.url),
  JSON.stringify(
    samples.map((s) => ({ text: s, tokens: tokenize(s) })),
    null,
    2,
  ) + '\n',
)
console.log(`已写入 ${samples.length} 条切分夹具`)
