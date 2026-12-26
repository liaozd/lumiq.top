'use client'

import type { Lang } from '@lumiq/shared'
import Link from 'next/link'
import { useMemo, useState } from 'react'
import { messagesFor } from '@/lib/messages'
import type { SearchIndex, SearchLang } from '@/lib/search'
import { query } from '@/lib/search'
import { Card, CardList } from './ui'

/** 搜索页：首次输入时才下载索引，查询在浏览器里完成，不需要服务端。 */
export function SearchPage({ lang }: { lang: Lang }) {
  const t = messagesFor(lang).search
  const [index, setIndex] = useState<SearchIndex | null>(null)
  const [q, setQ] = useState('')
  const [failed, setFailed] = useState(false)

  const hits = useMemo(
    () => (index && q.trim() ? query(index, q, lang as SearchLang) : []),
    [index, q, lang],
  )

  async function ensureIndex() {
    if (index || failed) return
    try {
      const res = await fetch('/content/search.json')
      if (!res.ok) throw new Error(String(res.status))
      setIndex((await res.json()) as SearchIndex)
    } catch {
      setFailed(true)
    }
  }

  return (
    <div>
      <h1 className="mb-6 text-3xl font-semibold">{t.title}</h1>
      <input
        type="search"
        value={q}
        placeholder={t.placeholder}
        aria-label={t.title}
        onChange={(e) => {
          setQ(e.target.value)
          ensureIndex()
        }}
        onFocus={ensureIndex}
        className="w-full border border-line px-3 py-2"
      />
      <p className="mt-2 text-sm text-ink-muted">{t.hint}</p>

      {q.trim() && !failed && hits.length === 0 && index && <p className="mt-6">{t.empty}</p>}
      {failed && <p className="mt-6">{t.empty}</p>}

      {hits.length > 0 && (
        <CardList>
          {hits.map((h) => (
            <Card
              key={h.id}
              href={h.url}
              title={h.title}
              summary={h.summary}
              meta={t.types[h.type]}
            />
          ))}
        </CardList>
      )}

      <noscript>
        <p className="mt-6">
          <Link href={lang === 'zh' ? '/posts/' : '/en/posts/'}>{t.hint}</Link>
        </p>
      </noscript>
    </div>
  )
}
