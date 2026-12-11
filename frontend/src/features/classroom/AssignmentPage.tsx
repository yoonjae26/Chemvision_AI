import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import QuizRunner from '../../components/QuizRunner'
import { api, post } from '../../services/api'
import type { AssignmentSummary, Feedback, MCQ } from '../../types'
import { ErrorBox, PageHeader, Spinner, useApi } from '../../components/ui'

type A = AssignmentSummary & { questions: MCQ[]; feedback: Feedback[] | null; answers: (number | null)[] | null }

export default function AssignmentPage() {
  const { t } = useTranslation()
  const { cid, aid } = useParams()
  const { data, error, loading, reload } = useApi<A>(() => api(`/classrooms/${cid}/assignments/${aid}`), [cid, aid])
  const [answers, setAnswers] = useState<(number | null)[]>([])
  const [err, setErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { if (data) setAnswers(data.answers ?? data.questions.map(() => null)) }, [data])

  const submit = async () => {
    if (answers.some((a) => a === null)) { setErr(new Error(t('practice.answerAll'))); return }
    if (!window.confirm(t('classes.submitConfirm'))) return
    setBusy(true); setErr(null)
    try { await post(`/classrooms/${cid}/assignments/${aid}/submit`, { answers }); reload() } catch (e) { setErr(e) } finally { setBusy(false) }
  }

  if (loading) return <Spinner />
  if (!data) return <ErrorBox error={error} />
  return (
    <div className="mx-auto max-w-4xl">
      <Link to="/classes" className="text-sm text-cyan-300 hover:underline">← {t('classes.title')}</Link>
      <PageHeader title={data.title} subtitle={data.description} />
      {data.submission && <div className="card mb-4 text-center text-xl font-semibold text-white">{t('classes.result')}: {data.submission.score}%</div>}
      <QuizRunner questions={data.questions} answers={answers} setAnswers={setAnswers} feedback={data.feedback} />
      <ErrorBox error={err} />
      {!data.submission && <button className="btn-primary mt-4" onClick={submit} disabled={busy}>{t('common.submit')}</button>}
    </div>
  )
}
