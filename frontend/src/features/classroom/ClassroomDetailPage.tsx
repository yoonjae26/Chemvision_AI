import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { api, del, openPrintable, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Classroom, Quiz, Topic } from '../../types'
import { ErrorBox, PageHeader, Spinner, Stat, useApi } from '../../components/ui'

interface Analytics {
  student_count: number; assignment_count: number; submission_count: number; average_score: number | null
  score_distribution: number[]
  students: { id: string; display_name: string; submissions: number; average_score: number | null }[]
  assignments: { id: string; title: string; submissions: number; completion_rate: number; average_score: number | null
    question_accuracy: { index: number; question: string; accuracy: number | null }[] }[]
  topics: { topic: string; accuracy: number; answers: number }[]
  common_misconceptions: { tag: string; count: number }[]
}

/** Single-series horizontal bar: one hue, value printed in text ink, native tooltip on hover. */
function Bar({ label, value, max = 100, suffix = '%' }: { label: string; value: number; max?: number; suffix?: string }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_2fr_3.5rem] items-center gap-2 text-sm" title={`${label}: ${value}${suffix}`}>
      <span className="truncate text-slate-300">{label}</span>
      <div className="h-2.5 rounded-r bg-navy-800"><div className="h-full rounded-r bg-cyan-400" style={{ width: `${max ? (100 * value) / max : 0}%` }} /></div>
      <span className="text-right text-slate-200">{value}{suffix}</span>
    </div>
  )
}

export default function ClassroomDetailPage() {
  const { t } = useTranslation()
  const { id } = useParams()
  const language = useSession((s) => s.language)
  const c = useApi<Classroom>(() => api(`/classrooms/${id}`), [id])
  const an = useApi<Analytics>(() => api(`/classrooms/${id}/analytics`), [id])
  const quizzes = useApi<{ items: Quiz[] }>(() => api('/teacher/quizzes'))
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${language}`), [language])
  const [email, setEmail] = useState('')
  const [quizId, setQuizId] = useState('')
  const [title, setTitle] = useState('')
  const [due, setDue] = useState('')
  const [err, setErr] = useState<unknown>(null)
  const tName = (x: string) => topics.data?.items.find((i) => i.id === x)?.title ?? x.replace(/_/g, ' ')
  const reload = () => { c.reload(); an.reload() }

  const addStudent = async () => { setErr(null); try { await post(`/classrooms/${id}/members`, { email }); setEmail(''); reload() } catch (e) { setErr(e) } }
  const assign = async () => {
    setErr(null)
    const q = quizzes.data?.items.find((x) => x.id === quizId)
    try {
      await post(`/classrooms/${id}/assignments`, { quiz_id: quizId, title: title || q?.title || 'Assignment', due_date: due ? new Date(due).toISOString() : null })
      setTitle(''); reload()
    } catch (e) { setErr(e) }
  }

  if (c.loading) return <Spinner />
  if (!c.data) return <ErrorBox error={c.error} />
  const a = an.data
  const distLabels = ['0–49', '50–69', '70–84', '85–100']

  return (
    <div className="space-y-4">
      <Link to="/teacher/classes" className="text-sm text-cyan-300 hover:underline">← {t('teacher.classTitle')}</Link>
      <PageHeader title={c.data.name} subtitle={`${t(`levels.${c.data.educational_level}`)} · ${t('teacher.joinCodeHint')}: ${c.data.join_code}`}>
        <button className="btn-ghost" onClick={() => openPrintable(`/classrooms/${id}/report?lang=${language}`)}>⎙ {t('teacher.report')}</button>
      </PageHeader>
      <ErrorBox error={err} />
      {a && (
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
          <Stat label={t('teacher.students')} value={a.student_count} />
          <Stat label={t('classes.assignments')} value={a.assignment_count} />
          <Stat label={t('teacher.submissions')} value={a.submission_count} />
          <Stat label={t('teacher.avgScore')} value={a.average_score ?? '–'} />
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        <section className="card space-y-3">
          <h2 className="h2">{t('teacher.students')}</h2>
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); addStudent() }}>
            <input aria-label={t('teacher.addStudent')} className="input" type="email" placeholder={t('teacher.addStudent')} value={email} onChange={(e) => setEmail(e.target.value)} required />
            <button className="btn-ghost">{t('common.add')}</button>
          </form>
          {a && a.students.length === 0 && <p className="muted">{t('teacher.noStudents')}</p>}
          <table className="w-full text-sm">
            <tbody>{a?.students.map((s) => (
              <tr key={s.id} className="border-t border-navy-800">
                <td className="py-1.5">{s.display_name}</td><td className="text-slate-400">{s.submissions}</td>
                <td className="text-right">{s.average_score ?? '–'}</td>
                <td className="w-8 text-right"><button aria-label={t('common.remove')} className="text-slate-500 hover:text-red-300" onClick={async () => { await del(`/classrooms/${id}/members/${s.id}`); reload() }}>✕</button></td>
              </tr>))}</tbody>
          </table>
        </section>
        <section className="card space-y-3">
          <h2 className="h2">{t('classes.assignments')}</h2>
          {quizzes.data?.items.length ? (
            <form className="grid gap-2 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); assign() }}>
              <select aria-label={t('teacher.pickQuiz')} className="input sm:col-span-2" value={quizId} onChange={(e) => setQuizId(e.target.value)} required>
                <option value="">{t('teacher.pickQuiz')}…</option>
                {quizzes.data.items.map((q) => <option key={q.id} value={q.id}>{q.title} ({q.questions.length})</option>)}
              </select>
              <input aria-label={t('teacher.assignTitle')} className="input" placeholder={t('teacher.assignTitle')} value={title} onChange={(e) => setTitle(e.target.value)} />
              <input aria-label={t('teacher.dueDate')} className="input" type="date" value={due} onChange={(e) => setDue(e.target.value)} />
              <button className="btn-primary sm:col-span-2">{t('teacher.assign')}</button>
            </form>
          ) : <p className="muted">{t('teacher.noQuiz')} <Link className="text-cyan-300" to="/teacher/quizzes">→</Link></p>}
          {a?.assignments.map((as) => (
            <details key={as.id} className="rounded-lg border border-navy-700 px-3 py-2">
              <summary className="cursor-pointer text-sm"><b className="text-white">{as.title}</b> · {t('teacher.completion')} {as.completion_rate}% · {t('teacher.avgScore')} {as.average_score ?? '–'}</summary>
              <div className="mt-2 space-y-1">
                <div className="label">{t('teacher.questionAccuracy')}</div>
                {as.question_accuracy.map((q) => <Bar key={q.index} label={`${q.index + 1}. ${q.question}`} value={q.accuracy ?? 0} />)}
              </div>
            </details>
          ))}
        </section>
      </div>
      {a && a.submission_count > 0 && (
        <div className="grid gap-4 lg:grid-cols-3">
          <section className="card space-y-2"><h2 className="h2">{t('teacher.distribution')}</h2>
            {a.score_distribution.map((n, i) => <Bar key={i} label={distLabels[i]} value={n} max={Math.max(...a.score_distribution, 1)} suffix="" />)}</section>
          <section className="card space-y-2"><h2 className="h2">{t('teacher.topicAccuracy')}</h2>
            {a.topics.map((x) => <Bar key={x.topic} label={tName(x.topic)} value={x.accuracy} />)}</section>
          <section className="card"><h2 className="h2 mb-2">{t('teacher.commonMisconceptions')}</h2>
            <ol className="space-y-1 text-sm">{a.common_misconceptions.map((m) => (
              <li key={m.tag} className="flex justify-between"><span className="text-orange-200">! {m.tag.replace(/_/g, ' ')}</span><b>{m.count}</b></li>))}</ol></section>
        </div>
      )}
    </div>
  )
}
