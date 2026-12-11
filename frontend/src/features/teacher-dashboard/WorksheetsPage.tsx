import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, downloadPost, openPrintablePost, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Language, Level, Topic } from '../../types'
import { Badge, ErrorBox, Field, PageHeader, Spinner, useApi } from '../../components/ui'

interface Worksheet {
  topic: string
  title: string
  language: Language
  educational_level: Level
  fill_in: { text: string; answer: string }[]
  word_bank: string[]
  calculations: { question: string; answer: string; formula_used: string; steps: string[] }[]
  short_answers: { question: string; answer: string }[]
}

export default function WorksheetsPage() {
  const { t } = useTranslation()
  const s = useSession()
  const [topic, setTopic] = useState('molar_concentration')
  const [level, setLevel] = useState<Level>(s.level)
  const [lang, setLang] = useState<Language>(s.language)
  const [counts, setCounts] = useState({ blanks: 5, calculations: 4, short_answers: 2 })
  const [ws, setWs] = useState<Worksheet | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${s.language}`), [s.language])

  const generate = async () => {
    setBusy(true); setError(null)
    try {
      setWs(await post<Worksheet>('/teacher/worksheets/generate', { topic, language: lang, educational_level: level, ...counts, seed: Date.now() % 100000 }))
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  const exportAs = async (format: 'html' | 'pdf', answers: boolean) => {
    if (!ws) return
    setError(null)
    try {
      if (format === 'html') await openPrintablePost('/teacher/worksheets/export', { worksheet: ws, format, answers })
      else await downloadPost('/teacher/worksheets/export', { worksheet: ws, format, answers }, `chemvision_worksheet_${ws.topic}_${ws.language}.pdf`)
    } catch (e) { setError(e) }
  }
  const setFill = (i: number, text: string) => ws && setWs({ ...ws, fill_in: ws.fill_in.map((x, k) => (k === i ? { ...x, text } : x)) })
  const setShort = (i: number, question: string) => ws && setWs({ ...ws, short_answers: ws.short_answers.map((x, k) => (k === i ? { ...x, question } : x)) })
  const num = (k: keyof typeof counts, max: number) => (
    <Field label={t(`worksheet.${k}`)} id={`w-${k}`}>
      <input id={`w-${k}`} className="input" type="number" min={0} max={max} value={counts[k]} onChange={(e) => setCounts({ ...counts, [k]: Number(e.target.value) })} />
    </Field>
  )

  return (
    <div className="space-y-4">
      <PageHeader title={t('worksheet.title')} subtitle={t('worksheet.sub')} />
      <section className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2"><Field label={t('teacher.topic')} id="wt"><select id="wt" className="input" value={topic} onChange={(e) => setTopic(e.target.value)}>
          {topics.data?.items.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}</select></Field></div>
        <Field label={t('common.level')} id="wl"><select id="wl" className="input" value={level} onChange={(e) => setLevel(e.target.value as Level)}>
          {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}</select></Field>
        <Field label={t('common.language')} id="wg"><select id="wg" className="input" value={lang} onChange={(e) => setLang(e.target.value as Language)}>
          {(['ko', 'vi', 'en'] as Language[]).map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}</select></Field>
        {num('blanks', 10)}{num('calculations', 10)}
        <div className="flex items-end gap-2 lg:col-span-6">
          <div className="w-40">{num('short_answers', 3)}</div>
          <button className="btn-ai" onClick={generate} disabled={busy}>✦ {busy ? t('common.generating') : t('common.generate')}</button>{busy && <Spinner />}
        </div>
      </section>
      <ErrorBox error={error} />
      {ws && (
        <section className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="h2">{ws.title}</h2>
            <div className="flex flex-wrap gap-2">
              <button className="btn-ghost" onClick={() => exportAs('html', false)}>{t('worksheet.printStudent')}</button>
              <button className="btn-ghost" onClick={() => exportAs('html', true)}>{t('worksheet.printKey')}</button>
              <button className="btn-primary" onClick={() => exportAs('pdf', true)}>⬇ PDF</button>
            </div>
          </div>
          {ws.fill_in.length > 0 && (
            <div>
              <div className="label">{t('worksheet.fill')}</div>
              <p className="mb-2 text-xs text-slate-400">{t('worksheet.bank')}: {ws.word_bank.join(' · ')}</p>
              {ws.fill_in.map((x, i) => (
                <div key={i} className="mb-1.5 flex items-start gap-2">
                  <span className="pt-2 text-cyan-300">{i + 1}.</span>
                  <textarea aria-label={`blank ${i + 1}`} className="input min-h-12 text-sm" value={x.text} onChange={(e) => setFill(i, e.target.value)} />
                  <Badge tone="slate">{x.answer}</Badge>
                </div>
              ))}
            </div>
          )}
          {ws.calculations.length > 0 && (
            <div>
              <div className="label flex items-center gap-2">{t('worksheet.calc')} <Badge tone="green">{t('trust.engine')}</Badge></div>
              <ol className="list-decimal space-y-1.5 pl-6 text-sm">
                {ws.calculations.map((c, i) => (
                  <li key={i}>{c.question} <span className="ml-2 font-mono text-emerald-300">→ {c.answer}</span>
                    <div className="text-xs text-slate-500">{c.steps.join(' → ')}</div></li>
                ))}
              </ol>
            </div>
          )}
          {ws.short_answers.length > 0 && (
            <div>
              <div className="label">{t('worksheet.short')}</div>
              {ws.short_answers.map((x, i) => (
                <textarea key={i} aria-label={`short ${i + 1}`} className="input mb-1.5 min-h-12 text-sm" value={x.question} onChange={(e) => setShort(i, e.target.value)} />
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  )
}
