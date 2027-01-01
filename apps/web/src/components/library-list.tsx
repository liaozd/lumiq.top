'use client'

import type { Lang } from '@lumiq/shared'
import { useState } from 'react'
import { messagesFor } from '@/lib/messages'
import { Card, CardList } from './ui'

export interface LibraryListItem {
  slug: string
  title: string
  originalTitle: string
  topics: string[]
  added: string
  reading: string
}

/** 知识库列表：按收录日期倒序，主题作为页内筛选。 */
export function LibraryList({ lang, items }: { lang: Lang; items: LibraryListItem[] }) {
  const t = messagesFor(lang).library
  const [topic, setTopic] = useState('')
  const topics = [...new Set(items.flatMap((i) => i.topics))].sort()
  const shown = topic ? items.filter((i) => i.topics.includes(topic)) : items

  return (
    <div>
      {topics.length > 0 && (
        <fieldset className="mb-6 flex flex-wrap gap-2 text-sm">
          <legend className="sr-only">{t.topics}</legend>
          <FilterLabel active={topic === ''} onClick={() => setTopic('')}>
            {t.allTopics}
          </FilterLabel>
          {topics.map((x) => (
            <FilterLabel key={x} active={topic === x} onClick={() => setTopic(x)}>
              {x}
            </FilterLabel>
          ))}
        </fieldset>
      )}
      {shown.length === 0 ? (
        <p className="text-ink-muted">{t.noEntries}</p>
      ) : (
        <CardList>
          {shown.map((i) => (
            <Card
              key={i.slug}
              href={`${lang === 'zh' ? '' : '/en'}/library/${i.slug}/`}
              title={i.title}
              summary={i.originalTitle}
              meta={`${i.reading} · ${i.added}`}
            />
          ))}
        </CardList>
      )}
    </div>
  )
}

function FilterLabel({
  active,
  onClick,
  children,
}: {
  active: boolean
  onClick: () => void
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={active ? 'underline' : 'text-ink-muted'}
    >
      {children}
    </button>
  )
}
