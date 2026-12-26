import { notFound } from 'next/navigation'
import { WorkPage } from '@/components/pages'
import { findWork } from '@/lib/content'
import { getContent, staticSlugs } from '@/lib/site'

const lang = 'en' as const
const type = 'works' as const

export function generateStaticParams() {
  return staticSlugs(getContent(), lang, type)
}

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const c = getContent()
  const item = findWork(c, slug, lang)
  if (!item) notFound()
  return <WorkPage lang={lang} slug={slug} />
}
