'use client'

import type { Lang } from '@lumiq/shared'
import { useState } from 'react'
import { messagesFor } from '@/lib/messages'

type Phase = 'idle' | 'busy' | 'answered' | 'limited' | 'failed'

/** 问答页：调用同源的 Agent 接口，按 SSE 读取阶段和回答。回答里的链接是站内页面。 */
export function AskPage({ lang }: { lang: Lang }) {
  const t = messagesFor(lang).ask
  const [phase, setPhase] = useState<Phase>('idle')
  const [question, setQuestion] = useState('')
  const [stage, setStage] = useState('')
  const [answer, setAnswer] = useState<{ text: string; citations: string[] } | null>(null)

  function renderText(text: string) {
    // 回答里的站内链接在服务端已经校验过都来自已发布内容
    const parts = text.split(/(\[([^\]]+)\]\((https:\/\/www\.lumiq\.top[^)\s]+)\))/g)
    return parts.map((part) => {
      const m = /^\[([^\]]+)\]\((https:\/\/www\.lumiq\.top[^)\s]+)\)$/.exec(part)
      return m ? (
        <a key={m[2]} href={m[2]}>
          {m[1]}
        </a>
      ) : (
        part
      )
    })
  }

  async function ask(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const message = question.trim()
    if (!message || phase === 'busy') return
    setPhase('busy')
    setStage('retrieving')
    setAnswer(null)
    try {
      const res = await fetch('/api/v1/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, lang }),
      })
      if (res.status === 429) {
        setPhase('limited')
        return
      }
      if (!res.ok || !res.body) {
        setPhase('failed')
        return
      }
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      for (;;) {
        const { value, done } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        // SSE 事件以空行分隔
        for (;;) {
          const index = buffer.indexOf('\n\n')
          if (index < 0) break
          const block = buffer.slice(0, index)
          buffer = buffer.slice(index + 2)
          const event = /^event: (\w+)/m.exec(block)?.[1]
          const data = /^data: (.+)$/m.exec(block)?.[1]
          if (!data) continue
          if (event === 'status') setStage(JSON.parse(data).stage)
          if (event === 'answer') setAnswer(JSON.parse(data))
          if (event === 'error') setPhase('failed')
        }
      }
      setPhase((p) => (p === 'failed' ? p : 'answered'))
    } catch {
      setPhase('failed')
    }
  }

  return (
    <div className="max-w-2xl">
      <h1 className="text-3xl font-semibold">{t.title}</h1>
      <p className="mt-3 text-ink-muted">{t.summary}</p>
      <form onSubmit={ask} className="mt-6 flex gap-3">
        <input
          type="text"
          value={question}
          placeholder={t.placeholder}
          aria-label={t.title}
          onChange={(e) => setQuestion(e.target.value)}
          className="w-full border border-line px-3 py-2"
        />
        <button type="submit" className="button button-invert" disabled={phase === 'busy'}>
          {t.title}
        </button>
      </form>
      <p className="mt-6 min-h-6 text-sm text-ink-muted">
        {phase === 'busy' && t.status[stage as keyof typeof t.status]}
        {phase === 'limited' && t.limited}
        {phase === 'failed' && t.failed}
      </p>
      {answer && (
        <div className="prose mt-4 whitespace-pre-wrap" aria-live="polite">
          {renderText(answer.text)}
        </div>
      )}
      {phase === 'answered' && (
        <button
          type="button"
          className="button mt-6"
          onClick={() => {
            setQuestion('')
            setAnswer(null)
            setPhase('idle')
            setStage('')
          }}
        >
          {t.askAnother}
        </button>
      )}
      <p className="mt-10 border-t border-line pt-4 text-sm text-ink-muted">{t.disclaimer}</p>
    </div>
  )
}
