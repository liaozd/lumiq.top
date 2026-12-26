import { WorksPage } from '@/components/pages'
import { pageMetadata } from '@/components/site'
import { messagesFor } from '@/lib/messages'
import { getContent, staticSlugs } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

const lang = 'zh' as const
const type = 'works' as const

export function generateStaticParams() {
  return staticSlugs(getContent(), lang, type)
}

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).work.all, path: hrefFor(lang, type) })
}

export default function Page() {
  return <WorksPage lang={lang} />
}
