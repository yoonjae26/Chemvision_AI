import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import QuizRunner from '../../components/QuizRunner'
import { api, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Feedback, MCQ, Topic } from '../../types'
import { ErrorBox, PageHeader, Spinner, useApi } from '../../components/ui'

export default function PracticePage() {
  const { t } = useTranslation()
  const { language, level } = useSession()
  const [params] = useSearchParams()
  const [topic, setTopic] = useState(params.get('topic') ?? '')
  const [count, setCount] = useState(5)
  const [qs, setQs] = useState<MCQ[] | null>(null)
  const [answers, setAnswers] = useState<(number | null)[]>([])
  const [fb, setFb] = useState<{ score: number; feedback: Feedback[] } | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${language}`), [language])

  const start = async () => {
    setBusy(true); setError(null); setFb(null)
    try {
      const r = await post<{ questions: MCQ[] }>('/practice/generate', { topic: topic || null, language, educational_level: level, count })
      setQs(r.questions); setAnswers(r.questions.map(() => null))
    } catch (e) { setError(e) } finally { setBusy(false) }
  }
  const check = async () => {
    if (!qs) return
    if (answers.some((a) => a === null)) { setError(new Error(t('practice.answerAll'))); return }
    setBusy(true); setError(null)
    try { setFb(await post('/practice/submit', { questions: qs, answers })) } catch (e) { setError(e) } finally { setBusy(false) }
  }

  return (
    <div className="mx-auto max-w-4xl">
      <PageHeader title={t('practice.title')} subtitle={t('practice.subtitle')} />
      <div className="card mb-4 flex flex-wrap items-end gap-3">
        <div className="min-w-56 flex-1">
          <label className="label" htmlFor="tp">{t('practice.topic')}</label>
          <select id="tp" className="input" value={topic} onChange={(e) => setTopic(e.target.value)}>
            <option value="">{t('practice.allTopics')}</option>
            {topics.data?.items.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="ct">{t('practice.count')}</label>
          <select id="ct" className="input" value={count} onChange={(e) => setCount(Number(e.target.value))}>{[3, 5, 8, 10].map((n) => <option key={n}>{n}</option>)}</select>
        </div>
        <button className="btn-primary" onClick={start} disabled={busy}>{qs ? t('practice.again') : t('practice.start')}</button>
      </div>
      <ErrorBox error={error} />
      {busy && <Spinner />}
      {qs && (
        <>
          {fb && <div className="card mb-4 text-center text-xl font-semibold text-white" role="status">{t('practice.score', { score: fb.score })}</div>}
          <QuizRunner questions={qs} answers={answers} setAnswers={setAnswers} feedback={fb?.feedback ?? null} />
          {!fb && <button className="btn-primary mt-4" onClick={check} disabled={busy}>{t('practice.check')}</button>}
        </>
      )}
    </div>
  )
}
