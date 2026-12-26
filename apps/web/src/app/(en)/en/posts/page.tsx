import { PostsPage } from '@/components/pages'
import { pageMetadata } from '@/components/site'
import { messagesFor } from '@/lib/messages'
import { getContent, staticSlugs } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

const lang = 'en' as const
const type = 'posts' as const

export function generateStaticParams() {
  return staticSlugs(getContent(), lang, type)
}

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).post.all, path: hrefFor(lang, type) })
}

export default function Page() {
  return <PostsPage lang={lang} />
}
