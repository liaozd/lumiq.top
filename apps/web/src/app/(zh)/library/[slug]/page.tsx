import { notFound } from 'next/navigation'
import { LibraryEntryPage } from '@/components/pages'
import { pageMetadata } from '@/components/site'
import { findLibrary } from '@/lib/content'
import { getContent, staticSlugs } from '@/lib/site'

const lang = 'zh' as const

export function generateStaticParams() {
  return staticSlugs(getContent(), lang, 'library')
}

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const entry = findLibrary(getContent(), slug, lang)
  if (!entry) notFound()
  return <LibraryEntryPage lang={lang} slug={slug} />
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const entry = findLibrary(getContent(), slug, lang)
  return pageMetadata({
    title: entry?.frontmatter.title ?? '',
    description: entry?.frontmatter.originalTitle,
    path: `/library/${slug}/`,
  })
}
