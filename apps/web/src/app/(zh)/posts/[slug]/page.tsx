import { notFound } from 'next/navigation'
import { PostPage } from '@/components/pages'
import { postsIn } from '@/lib/content'
import { getContent, staticSlugs } from '@/lib/site'

const lang = 'zh' as const
const type = 'posts' as const

export function generateStaticParams() {
  return staticSlugs(getContent(), lang, type)
}

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params
  const c = getContent()
  const item = postsIn(c, lang).find((p) => p.slug === slug)
  if (!item) notFound()
  return <PostPage lang={lang} slug={slug} />
}
