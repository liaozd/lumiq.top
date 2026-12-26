import { notFound } from 'next/navigation'
import { SimplePage } from '@/components/pages'
import { pageMetadata } from '@/components/site'
import { findPage } from '@/lib/content'
import { getContent } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

const lang = 'zh' as const
const name = 'contact'

export function generateMetadata() {
  const page = findPage(getContent(), name, lang)
  return pageMetadata({
    title: page?.frontmatter.title ?? name,
    description: page?.frontmatter.summary,
    path: hrefFor(lang, name),
  })
}

export default function Page() {
  if (!findPage(getContent(), name, lang)) notFound()
  return <SimplePage lang={lang} slug={name} />
}
