import type { Lang } from '@lumiq/shared'
import Link from 'next/link'
import type { Content } from '@/lib/content'
import { formatDate } from '@/lib/messages'

export function PageTitle({ title, summary }: { title: string; summary?: string }) {
  return (
    <div className="mb-8">
      <h1 className="text-3xl font-semibold">{title}</h1>
      {summary && <p className="mt-3 text-lg text-ink-muted">{summary}</p>}
    </div>
  )
}

export function DateLine({ iso, lang }: { iso: string; lang: Lang }) {
  return <time dateTime={iso}>{formatDate(iso, lang)}</time>
}

export function CardList({ children }: { children: React.ReactNode }) {
  return <ul className="grid gap-6">{children}</ul>
}

export function Card({
  href,
  title,
  summary,
  meta,
}: {
  href: string
  title: string
  summary: string
  meta?: React.ReactNode
}) {
  return (
    <li className="border-t border-line pt-4">
      <Link href={href} className="no-underline font-semibold">
        {title}
      </Link>
      <p className="mt-1 text-ink-muted">{summary}</p>
      {meta && <p className="mt-1 text-sm text-ink-muted">{meta}</p>}
    </li>
  )
}

export type { Content }
