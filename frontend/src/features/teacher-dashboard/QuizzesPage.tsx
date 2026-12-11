import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, del, openPrintable, patch, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Language, Level, MCQ, Quiz, Topic } from '../../types'
import { Badge, ErrorBox, Field, PageHeader, Spinner, useApi } from '../../components/ui'

function QuizEditor({ quiz, onSaved }: { quiz: Quiz; onSaved: () => void }) {
  const { t } = useTranslation()
  const [qs, setQs] = useState<MCQ[]>(quiz.questions)
  const [title, setTitle] = useState(quiz.title)
  const [err, setErr] = useState<unknown>(null)
  const upd = (i: number, q: Partial<MCQ>) => setQs(qs.map((x, k) => (k === i ? { ...x, ...q } : x)))
  const save = async () => { try { await patch(`/teacher/quizzes/${quiz.id}`, { title, questions: qs }); onSaved() } catch (e) { setErr(e) } }
  return (
    <div className="space-y-3">
      <input aria-label="title" className="input font-semibold" value={title} onChange={(e) => setTitle(e.target.value)} />
      {qs.map((q, i) => (
        <div key={i} className="space-y-1.5 rounded-lg border border-navy-700 p-3">
          <div className="flex items-center gap-2"><span className="text-cyan-300">{i + 1}.</span>
            <textarea aria-label="question" className="input min-h-12" value={q.question} onChange={(e) => upd(i, { question: e.target.value })} />
            {q.kind === 'calculation' && <Badge tone="green">{t('trust.engine')}</Badge>}</div>
          {q.options.map((o, k) => (
            <label key={k} className="flex items-center gap-2 pl-6 text-sm">
              <input type="radio" name={`a${quiz.id}${i}`} checked={q.answer_index === k} onChange={() => upd(i, { answer_index: k })} aria-label={t('teacher.answer')} />
              <span className="w-4 text-slate-400">{String.fromCharCode(65 + k)}</span>
              <input className="input" value={o} onChange={(e) => upd(i, { options: q.options.map((x, j) => (j === k ? e.target.value : x)) })} aria-label={`${t('teacher.addOption')} ${k + 1}`} />
            </label>
          ))}
          <textarea aria-label={t('practice.explanation')} className="input ml-6 min-h-10 text-xs" value={q.explanation ?? ''} onChange={(e) => upd(i, { explanation: e.target.value })} />
          <button className="text-xs text-red-300 hover:underline" onClick={() => setQs(qs.filter((_, k) => k !== i))}>{t('common.remove')}</button>
        </div>
      ))}
      <ErrorBox error={err} />
      <button className="btn-primary" onClick={save} disabled={!qs.length}>{t('common.save')}</button>
    </div>
  )
}

export default function QuizzesPage() {
  const { t } = useTranslation()
  const s = useSession()
  const [topic, setTopic] = useState('mole_concept')
  const [level, setLevel] = useState<Level>(s.level)
  const [lang, setLang] = useState<Language>(s.language)
  const [diff, setDiff] = useState('mixed')
  const [count, setCount] = useState(6)
  const [calc, setCalc] = useState(2)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [open, setOpen] = useState<string | null>(null)
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${s.language}`), [s.language])
  const list = useApi<{ items: Quiz[] }>(() => api('/teacher/quizzes'))

  const generate = async () => {
    setBusy(true); setError(null)
    try {
      const q = await post<Quiz>('/teacher/quizzes/generate', { topic, educational_level: level, language: lang, difficulty: diff, question_count: count, calculation_count: Math.min(calc, count) })
      list.reload(); setOpen(q.id)
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-4">
      <PageHeader title={t('teacher.quizTitle')} subtitle={t('teacher.quizSub')} />
      <section className="card grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2"><Field label={t('teacher.topic')} id="qt"><select id="qt" className="input" value={topic} onChange={(e) => setTopic(e.target.value)}>
          {topics.data?.items.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}</select></Field></div>
        <Field label={t('common.level')} id="ql"><select id="ql" className="input" value={level} onChange={(e) => setLevel(e.target.value as Level)}>
          {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}</select></Field>
        <Field label={t('common.language')} id="qg"><select id="qg" className="input" value={lang} onChange={(e) => setLang(e.target.value as Language)}>
          {(['ko', 'vi', 'en'] as Language[]).map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}</select></Field>
        <Field label={t('teacher.difficulty')} id="qd"><select id="qd" className="input" value={diff} onChange={(e) => setDiff(e.target.value)}>
          {['mixed', 'easy', 'medium', 'hard'].map((d) => <option key={d} value={d}>{t(`teacher.diff.${d}`)}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-2">
          <Field label={t('teacher.questionCount')} id="qn"><input id="qn" className="input" type="number" min={1} max={20} value={count} onChange={(e) => setCount(Number(e.target.value))} /></Field>
          <Field label={t('teacher.calcCount')} id="qc"><input id="qc" className="input" type="number" min={0} max={10} value={calc} onChange={(e) => setCalc(Number(e.target.value))} /></Field>
        </div>
        <div className="flex items-center gap-2 lg:col-span-6"><button className="btn-ai" onClick={generate} disabled={busy}>✦ {busy ? t('common.generating') : t('common.generate')}</button>{busy && <Spinner />}</div>
        <div className="lg:col-span-6"><ErrorBox error={error} /></div>
      </section>
      <section className="card">
        <h2 className="h2 mb-2">{t('teacher.myQuizzes')}</h2>
        {list.loading && <Spinner />}
        {list.data?.items.length === 0 && <p className="muted">{t('common.none')}</p>}
        <ul className="divide-y divide-navy-800">
          {list.data?.items.map((q) => (
            <li key={q.id} className="py-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button className="min-w-0 flex-1 text-left" onClick={() => setOpen(open === q.id ? null : q.id)} aria-expanded={open === q.id}>
                  <div className="text-sm font-medium text-white">{open === q.id ? '▾' : '▸'} {q.title}</div>
                  <div className="text-xs text-slate-400">{q.questions.length} Q · {t(`levels.${q.educational_level}`)} · {t(`langs.${q.language}`)} · {q.model}</div>
                </button>
                <button className="btn-ghost" onClick={() => openPrintable(`/teacher/quizzes/${q.id}/export`)}>⎙ {t('common.export')}</button>
                <button className="btn-danger" onClick={async () => { await del(`/teacher/quizzes/${q.id}`); list.reload() }}>{t('common.delete')}</button>
              </div>
              {open === q.id && <div className="mt-3"><QuizEditor quiz={q} onSaved={list.reload} /></div>}
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
