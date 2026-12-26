import { notFound } from 'next/navigation'
import { AskPage } from '@/components/ask-page'
import { pageMetadata } from '@/components/site'
import { messagesFor } from '@/lib/messages'
import { hrefFor } from '@/lib/urls'

const lang = 'zh' as const

// 问答页依赖内容服务。构建时打开 NEXT_PUBLIC_ENABLE_ASK 才生成
const enabled = process.env.NEXT_PUBLIC_ENABLE_ASK === '1'

export function generateMetadata() {
  return pageMetadata({ title: messagesFor(lang).ask.title, path: hrefFor(lang, 'ask') })
}

export default function Page() {
  if (!enabled) notFound()
  return <AskPage lang={lang} />
}
