import { SearchPage } from '@/components/search-page'
import { pageMetadata } from '@/components/site'
import { messagesFor } from '@/lib/messages'
import { hrefFor } from '@/lib/urls'

const lang = 'zh' as const

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).search.title, path: hrefFor(lang, 'search') })
}

export default function Page() {
  return <SearchPage lang={lang} />
}
