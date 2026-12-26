import Link from 'next/link'
import '@/app/globals.css'
import type { Lang } from '@lumiq/shared'
import type { Metadata } from 'next'
import { navItems } from '@/lib/content'
import { messagesFor } from '@/lib/messages'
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
