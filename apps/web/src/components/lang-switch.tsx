'use client'

import type { Lang } from '@lumiq/shared'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { messagesFor } from '@/lib/messages'
import { hrefFor } from '@/lib/urls'

/** 另一种语言的对应页面地址；对方没有这一页时退回对方首页。 */
export function otherLangHref(pathname: string, target: Lang, knownPaths: string[]): string {
  const home = hrefFor(target)
  const prefix = target === 'en' ? '/en' : ''
  // 去掉可能存在的 /en 前缀，再按目标语言加回去
  const bare = pathname.replace(/^\/en(?=\/|$)/, '') || '/'
  const candidate = bare === '/' ? `${prefix}/` : `${prefix}${bare.replace(/\/+$/, '')}/`
  return knownPaths.includes(candidate) ? candidate : home
}

export function LangSwitch({ lang, knownPaths }: { lang: Lang; knownPaths: string[] }) {
  const pathname = usePathname()
  const target: Lang = lang === 'zh' ? 'en' : 'zh'
  return (
    <Link
      href={otherLangHref(pathname, target, knownPaths)}
      hrefLang={target}
      className="no-underline"
      title={messagesFor(target).langSwitchTitle}
    >
      {messagesFor(lang).langSwitch}
    </Link>
  )
}
