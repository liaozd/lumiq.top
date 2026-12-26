import { HomePage } from '@/components/pages'
import { pageMetadata } from '@/components/site'
import { findPage } from '@/lib/content'
import { messagesFor } from '@/lib/messages'
import { getContent } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

const lang = 'en' as const

export function generateMetadata() {
  const hero = findPage(getContent(), 'home', lang)
  return pageMetadata({
    title: messagesFor(lang).siteName,
    description: hero?.frontmatter.summary,
    path: hrefFor(lang),
  })
}

export default function Page() {
  return <HomePage lang={lang} />
}
