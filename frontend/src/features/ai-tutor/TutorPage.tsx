import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { api, post } from '../../services/api'
import { SIMULATION_ROUTES } from '../../lib/chem'
import { useSession } from '../../stores/session'
import type { CalcResult, TutorResponse } from '../../types'
import { Badge, Equation, ErrorBox, Markdown, Note, Spinner, useApi } from '../../components/ui'
import StepsCard from '../mole-calculator/StepsCard'

type Msg = { role: 'user' | 'assistant'; content: string; payload?: TutorResponse }

function Feedback({ messageId }: { messageId: string }) {
  const { t } = useTranslation()
  const [rating, setRating] = useState<number | null>(null)
  const [category, setCategory] = useState('general')
  const send = async (r: number, c = category) => {
    setRating(r)
    try { await post('/ai/feedback', { message_id: messageId, rating: r, category: c }) } catch { setRating(null) }
  }
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
      <span>{t('tutor.feedback.ask')}</span>
      <button aria-label="helpful" className={`chip ${rating === 1 ? 'border-emerald-400 text-emerald-200' : 'border-navy-600'}`} onClick={() => send(1)}>👍</button>
      <button aria-label="not helpful" className={`chip ${rating === -1 ? 'border-red-400 text-red-200' : 'border-navy-600'}`} onClick={() => send(-1)}>👎</button>
      {rating === -1 && (
        <select className="input !w-auto !py-0.5 text-xs" value={category} onChange={(e) => { setCategory(e.target.value); send(-1, e.target.value) }}>
          {['general', 'wrong_fact', 'wrong_calc', 'unclear', 'language', 'other'].map((c) => <option key={c} value={c}>{t(`tutor.feedback.${c}`)}</option>)}
        </select>
      )}
      {rating !== null && <span className="text-emerald-300">{t('tutor.feedback.thanks')}</span>}
    </div>
  )
}

function EngineCard({ calc }: { calc: NonNullable<TutorResponse['calculation']> }) {
  const { t } = useTranslation()
  if (calc.error) return null
  const bal = (calc.balance ?? (calc.balanced_equation ? calc : null)) as { balanced_equation: string } | null
  if (bal) {
    return (
      <div className="mt-3 rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3">
        <div className="mb-1 flex items-center justify-between"><span className="label !mb-0">{t('tutor.engine')}</span><Badge tone="green">{t('trust.engine')}</Badge></div>
        <Equation eq={bal.balanced_equation} className="text-lg text-white" />
        <Link className="mt-2 inline-block text-xs text-cyan-300 hover:underline" to={`/reactions?eq=${encodeURIComponent(bal.balanced_equation)}`}>→ {t('nav.reactions')}</Link>
      </div>
    )
  }
  return calc.result ? <div className="mt-3"><StepsCard r={calc as CalcResult} /></div> : null
}

export default function TutorPage() {
  const { t } = useTranslation()
  const { language, level } = useSession()
  const [params, setParams] = useSearchParams()
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [convId, setConvId] = useState<string | null>(null)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const history = useApi<{ items: { id: string; title: string; created_at: string }[] }>(() => api('/ai/conversations'), [convId])
  const status = useApi<{ mode: string }>(() => api('/ai/status'))
  const end = useRef<HTMLDivElement>(null)
  const sentQ = useRef(false)

  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }) }, [msgs, busy])

  const send = async (message: string) => {
    if (!message.trim() || busy) return
    setMsgs((m) => [...m, { role: 'user', content: message }])
    setText(''); setBusy(true); setError(null)
    try {
      const r = await post<TutorResponse>('/ai/chat', { message, language, educational_level: level, conversation_id: convId })
      setConvId(r.conversation_id)
      setMsgs((m) => [...m, { role: 'assistant', content: r.answer, payload: r }])
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  useEffect(() => {
    const q = params.get('q')
    if (q && !sentQ.current) {
      sentQ.current = true
      const p = new URLSearchParams(params); p.delete('q'); setParams(p, { replace: true })
      send(q)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const openConv = async (id: string) => {
    const c = await api<{ messages: { role: 'user' | 'assistant'; content: string; payload: TutorResponse | null }[] }>(`/ai/conversations/${id}`)
    setConvId(id)
    setMsgs(c.messages.map((m) => ({ role: m.role, content: m.content, payload: m.payload ?? undefined })))
  }

  const suggestions = t('tutor.suggestions', { returnObjects: true }) as string[]

  return (
    <div className="grid h-[calc(100vh-7.5rem)] gap-4 lg:grid-cols-[220px_1fr]">
      <aside className="card hidden !p-2 lg:block">
        <button className="btn-ghost mb-2 w-full" onClick={() => { setMsgs([]); setConvId(null) }}>+ {t('tutor.newChat')}</button>
        <div className="label px-1">{t('tutor.history')}</div>
        <ul className="space-y-0.5 overflow-y-auto">
          {history.data?.items.map((c) => (
            <li key={c.id}><button onClick={() => openConv(c.id)} className={`w-full truncate rounded-md px-2 py-1.5 text-left text-xs ${c.id === convId ? 'bg-violet-500/15 text-violet-100' : 'text-slate-300 hover:bg-navy-800'}`}>{c.title || '…'}</button></li>
          ))}
        </ul>
      </aside>
      <section className="flex min-h-0 flex-col rounded-xl border border-navy-700 bg-navy-900/60">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-navy-700 px-4 py-3">
          <div>
            <h1 className="h2 text-violet-200">✦ {t('tutor.title')}</h1>
            <p className="text-xs text-slate-400">{t('tutor.subtitle')}</p>
          </div>
          <div className="flex gap-1.5"><Badge tone="slate">{t(`levels.${level}`)}</Badge><Badge tone="slate">{t(`langs.${language}`)}</Badge></div>
        </header>
        <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
          {status.data?.mode === 'offline' && <Note tone="green">{t('tutor.offline')}</Note>}
          {msgs.length === 0 && (
            <div className="space-y-3">
              <p className="text-sm text-slate-300">{t('tutor.intro')}</p>
              <div className="flex flex-wrap gap-2">
                {suggestions.map((s) => <button key={s} className="chip border-violet-400/40 px-3 py-1 text-sm text-violet-100 hover:bg-violet-500/10" onClick={() => send(s)}>{s}</button>)}
              </div>
            </div>
          )}
          {msgs.map((m, i) => m.role === 'user' ? (
            <div key={i} className="ml-auto max-w-[80%] rounded-2xl rounded-br-sm bg-cyan-500/15 px-4 py-2 text-sm text-cyan-50">{m.content}</div>
          ) : (
            <div key={i} className="max-w-[92%] rounded-2xl rounded-bl-sm border border-violet-500/25 bg-navy-850 px-4 py-3">
              {m.payload && (
                <div className="mb-2 flex flex-wrap gap-1.5">
                  <Badge tone="violet">{m.payload.mode === 'llm' ? `${t('trust.ai')} · ${m.payload.model}` : m.payload.mode === 'guard' ? t('tutor.guard') : t('common.offlineMode')}</Badge>
                  <Badge tone="slate">{t(`tutor.intent.${m.payload.intent}`, { defaultValue: m.payload.intent })}</Badge>
                </div>
              )}
              <Markdown text={m.content} />
              {m.payload?.calculation && <EngineCard calc={m.payload.calculation} />}
              {m.payload?.validation_issues?.some((v) => v.endsWith('not_quoted')) && <div className="mt-2"><Note>{t('tutor.validation')}</Note></div>}
              {m.payload && m.payload.sources.length > 0 && (
                <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs">
                  <span className="text-slate-400">{t('tutor.sources')}:</span>
                  {m.payload.sources.map((s, k) => (
                    <Badge key={k} tone="green" title={s.note ?? s.license}>
                      {s.citation ? `[${s.citation}] ` : ''}{s.title}{s.page ? ` · p.${s.page}` : ''}
                    </Badge>))}
                </div>
              )}
              {m.payload && (m.payload.related_topics.length > 0 || m.payload.simulation) && (
                <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
                  {m.payload.related_topics.length > 0 && <span className="text-slate-400">{t('tutor.related')}:</span>}
                  {m.payload.related_topics.map((r) => <button key={r} className="chip border-navy-600 text-slate-300 hover:border-cyan-400" onClick={() => send(r)}>{r}</button>)}
                  {m.payload.simulation && SIMULATION_ROUTES[m.payload.simulation] && (
                    <Link className="chip border-cyan-400/50 text-cyan-200" to={SIMULATION_ROUTES[m.payload.simulation]}>▶ {t(`sims.${m.payload.simulation}`)}</Link>
                  )}
                </div>
              )}
              {m.payload?.message_id && <Feedback messageId={m.payload.message_id} />}
            </div>
          ))}
          {busy && <Spinner label={t('tutor.thinking')} />}
          <ErrorBox error={error} />
          <div ref={end} />
        </div>
        <form className="flex gap-2 border-t border-navy-700 p-3" onSubmit={(e) => { e.preventDefault(); send(text) }}>
          <label htmlFor="msg" className="sr-only">{t('tutor.placeholder')}</label>
          <input id="msg" className="input flex-1" placeholder={t('tutor.placeholder')} value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} />
          <button className="btn-ai" disabled={busy || !text.trim()}>{t('tutor.send')}</button>
        </form>
      </section>
    </div>
  )
}
