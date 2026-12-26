'use client'

import type { Lang } from '@lumiq/shared'
import { useState } from 'react'
import { messagesFor } from '@/lib/messages'

type State = 'idle' | 'sending' | 'done' | 'invalid' | 'limited' | 'failed'

/** 联系表单：提交到同源的内容服务。诱饵字段对人类隐藏，机器人往往会填。 */
export function ContactForm({ lang }: { lang: Lang }) {
  const t = messagesFor(lang).contactForm
  const [state, setState] = useState<State>('idle')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [body, setBody] = useState('')
  const [honeypot, setHoneypot] = useState('')

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (state === 'sending') return
    if (!name.trim() || !email.includes('@') || !body.trim()) {
      setState('invalid')
      return
    }
    setState('sending')
    try {
      const res = await fetch('/api/v1/inquiries', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, email, body, website: honeypot }),
      })
      if (res.status === 429) setState('limited')
      else if (res.ok) setState('done')
      else setState('failed')
    } catch {
      setState('failed')
    }
  }

  if (state === 'done') return <p className="mt-10 border-t border-line pt-6">{t.done}</p>

  const field = 'w-full border border-line px-3 py-2'

  return (
    <form onSubmit={submit} className="relative mt-10 border-t border-line pt-6" noValidate>
      <h2 className="mb-4 text-xl font-semibold">{t.heading}</h2>
      <div className="grid gap-4">
        <label className="grid gap-1 text-sm">
          {t.name}
          <input
            className={field}
            value={name}
            onChange={(e) => setName(e.target.value)}
            autoComplete="name"
          />
        </label>
        <label className="grid gap-1 text-sm">
          {t.email}
          <input
            className={field}
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
          />
        </label>
        <label className="grid gap-1 text-sm">
          {t.body}
          <textarea
            className={field}
            rows={5}
            value={body}
            onChange={(e) => setBody(e.target.value)}
          />
        </label>
        {/* 诱饵字段：样式上移出视口，对人类不可见 */}
        <div className="absolute -left-[9999px]" aria-hidden="true">
          <label>
            {t.websiteTitle}
            <input tabIndex={-1} autoComplete="off" onChange={(e) => setHoneypot(e.target.value)} />
          </label>
        </div>
      </div>
      <button type="submit" className="button button-invert mt-4" disabled={state === 'sending'}>
        {state === 'sending' ? t.sending : t.submit}
      </button>
      {state === 'invalid' && <p className="mt-3 text-sm">{t.invalid}</p>}
      {state === 'limited' && <p className="mt-3 text-sm">{t.limited}</p>}
      {state === 'failed' && <p className="mt-3 text-sm">{t.failed}</p>}
    </form>
  )
}
