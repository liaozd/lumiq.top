import Link from 'next/link'
import '@/app/globals.css'
import type { Lang } from '@lumiq/shared'
import type { Metadata } from 'next'
import { type Content, navItems } from '@/lib/content'
import { formatDate, messagesFor } from '@/lib/messages'
import { getContent, knownPaths } from '@/lib/site'
import { hrefFor } from '@/lib/urls'
import { LangSwitch } from './lang-switch'

/** 每种语言的根布局：html、导航、语言切换、页脚。 */
export function SiteLayout({ lang, children }: { lang: Lang; children: React.ReactNode }) {
  const c = getContent()
  const t = messagesFor(lang)
  const nav = navItems(c, lang)
  const target: Lang = lang === 'zh' ? 'en' : 'zh'

  return (
    <html lang={t.htmlLang}>
      <body>
        <a href="#main" className="sr-only focus:not-sr-only">
          {t.skipToContent}
        </a>
        <header className="border-b border-line">
          <div className="wrap flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-4">
            <Link href={hrefFor(lang)} className="no-underline font-semibold">
              {t.siteName}
            </Link>
            <nav aria-label={lang === 'zh' ? '主导航' : 'Main'}>
              <ul className="flex flex-wrap gap-x-5 text-sm">
                {nav.map((item) => (
                  <li key={item.key}>
                    <Link href={item.href} className="no-underline">
                      {t.nav[item.key]}
                    </Link>
                  </li>
                ))}
                <li>
                  <LangSwitch lang={lang} knownPaths={knownPaths(c, target)} />
                </li>
              </ul>
            </nav>
          </div>
        </header>
        <main id="main" className="wrap py-10">
          {children}
        </main>
        <footer className="border-t border-line">
          <div className="wrap py-6 text-sm text-ink-muted">{t.siteName}</div>
        </footer>
      </body>
    </html>
  )
}

export function pageMetadata(input: {
  title: string
  description?: string
  path: string
}): Metadata {
  return {
    title: input.title,
    description: input.description,
    alternates: { canonical: input.path },
  }
}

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
