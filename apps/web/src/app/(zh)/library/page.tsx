import { notFound } from 'next/navigation'
import { LibraryList, type LibraryListItem } from '@/components/library-list'
import { pageMetadata } from '@/components/site'
import { PageTitle } from '@/components/ui'
import { libraryIn } from '@/lib/content'
import { messagesFor } from '@/lib/messages'
import { getContent } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

const lang = 'zh' as const

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).library.all, path: hrefFor(lang, 'library') })
}

export default function Page() {
  const t = messagesFor(lang).library
  const items: LibraryListItem[] = libraryIn(getContent(), lang).map((l) => ({
    slug: l.slug,
    title: l.frontmatter.title,
    originalTitle: l.frontmatter.originalTitle,
    topics: l.frontmatter.topics,
    added: l.frontmatter.added,
    reading: t.reading[l.frontmatter.status],
  }))
  // 没有任何条目时不生成列表页，导航里也不会出现知识库
  if (items.length === 0) notFound()
  return (
    <>
      <PageTitle title={t.all} summary={t.summary} />
      <LibraryList lang={lang} items={items} />
    </>
  )
}
