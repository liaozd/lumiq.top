import { AskPage } from '@/components/ask-page'
import { pageMetadata } from '@/components/site'
import { messagesFor } from '@/lib/messages'
import { hrefFor } from '@/lib/urls'

const lang = 'en' as const

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).ask.title, path: hrefFor(lang, 'ask') })
}

export default function Page() {
  return <AskPage lang={lang} />
}
