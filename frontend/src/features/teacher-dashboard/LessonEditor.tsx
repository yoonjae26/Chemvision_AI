import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { api, openPrintable, patch } from '../../services/api'
import { SIMULATION_ROUTES } from '../../lib/chem'
import type { Lesson, LessonContent } from '../../types'
import { Badge, ErrorBox, Note, PageHeader, Spinner, useApi } from '../../components/ui'

/** Editable list of strings, one per line. */
function Lines({ value, onChange, label }: { value: string[]; onChange: (v: string[]) => void; label: string }) {
  return <textarea aria-label={label} className="input min-h-24" value={value.join('\n')} onChange={(e) => onChange(e.target.value.split('\n'))} />
}

export default function LessonEditor() {
  const { t } = useTranslation()
  const { id } = useParams()
  const { data, error, loading } = useApi<Lesson>(() => api(`/teacher/lessons/${id}`), [id])
  const [c, setC] = useState<LessonContent | null>(null)
  const [status, setStatus] = useState('draft')
  const [saved, setSaved] = useState(false)
  const [err, setErr] = useState<unknown>(null)

  useEffect(() => { if (data) { setC(data.content); setStatus(data.status) } }, [data])
  if (loading) return <Spinner />
  if (!data || !c) return <ErrorBox error={error} />

  const set = <K extends keyof LessonContent>(k: K, v: LessonContent[K]) => { setC({ ...c, [k]: v }); setSaved(false) }
  const save = async () => {
    setErr(null)
    const { _meta, ...content } = c
    void _meta
    const clean = { ...content, learning_objectives: content.learning_objectives.filter((x) => x.trim()),
      prerequisite_knowledge: content.prerequisite_knowledge.filter((x) => x.trim()),
      scientific_explanations: content.scientific_explanations.filter((x) => x.trim()),
      misconceptions: content.misconceptions.filter((x) => x.trim()), answer_key: content.answer_key.filter((x) => x.trim()) }
    try { await patch(`/teacher/lessons/${id}`, { content: clean, status }); setSaved(true) } catch (e) { setErr(e) }
  }
  const section = (title: string, body: React.ReactNode) => <section className="card space-y-2"><h2 className="h2">{title}</h2>{body}</section>

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <Link to="/teacher/lessons" className="text-sm text-cyan-300 hover:underline">← {t('teacher.myLessons')}</Link>
      <PageHeader title={t('teacher.editLesson')}>
        <select aria-label={t('common.status')} className="input !w-auto" value={status} onChange={(e) => { setStatus(e.target.value); setSaved(false) }}>
          {['draft', 'published', 'archived'].map((s) => <option key={s} value={s}>{t(`teacher.status.${s}`)}</option>)}
        </select>
        <button className="btn-primary" onClick={save}>{saved ? `✓ ${t('common.saved')}` : t('common.save')}</button>
        <button className="btn-ghost" onClick={async () => { await save(); openPrintable(`/teacher/lessons/${id}/export`) }}>⎙ {t('common.export')}</button>
      </PageHeader>
      <div className="flex flex-wrap gap-1.5">
        <Badge tone="violet">{t('teacher.generatedBy')} {data.model}</Badge>
        <Badge tone="slate">{t(`levels.${data.educational_level}`)}</Badge><Badge tone="slate">{t(`langs.${data.language}`)}</Badge>
      </div>
      <Note tone="violet">{t('trust.ai')}</Note>
      <ErrorBox error={err} />
      <input aria-label="title" className="input !text-xl font-semibold" value={c.lesson_title} onChange={(e) => set('lesson_title', e.target.value)} />
      {section(t('teacher.objectivesLabel'), <Lines label={t('teacher.objectivesLabel')} value={c.learning_objectives} onChange={(v) => set('learning_objectives', v)} />)}
      {section(t('teacher.prereq'), <Lines label={t('teacher.prereq')} value={c.prerequisite_knowledge} onChange={(v) => set('prerequisite_knowledge', v)} />)}
      {section(t('teacher.intro'), <textarea aria-label={t('teacher.intro')} className="input min-h-20" value={c.introduction} onChange={(e) => set('introduction', e.target.value)} />)}
      {section(t('teacher.concepts'), c.core_concepts.map((cc, i) => (
        <div key={i} className="space-y-1 rounded-lg border border-navy-700 p-2">
          <input aria-label="concept title" className="input font-medium" value={cc.title} onChange={(e) => set('core_concepts', c.core_concepts.map((x, k) => (k === i ? { ...x, title: e.target.value } : x)))} />
          <textarea aria-label="concept" className="input min-h-16" value={cc.explanation} onChange={(e) => set('core_concepts', c.core_concepts.map((x, k) => (k === i ? { ...x, explanation: e.target.value } : x)))} />
        </div>
      )))}
      {section(t('teacher.explanations'), <Lines label={t('teacher.explanations')} value={c.scientific_explanations} onChange={(v) => set('scientific_explanations', v)} />)}
      {section(t('teacher.visualizations'), <div className="flex flex-wrap gap-2">{c.visualizations.map((v, i) => (
        <Link key={i} to={`${SIMULATION_ROUTES[v.simulation] ?? '/'}?present=1`} className="chip border-cyan-400/50 px-3 py-1 text-cyan-100">▶ {t(`sims.${v.simulation}`)}{v.purpose && ` — ${v.purpose}`}</Link>
      ))}</div>)}
      {section(t('teacher.activities'), c.interactive_activities.map((a, i) => (
        <div key={i} className="grid gap-1 rounded-lg border border-navy-700 p-2 sm:grid-cols-[1fr_90px]">
          <input aria-label="activity" className="input font-medium" value={a.title} onChange={(e) => set('interactive_activities', c.interactive_activities.map((x, k) => (k === i ? { ...x, title: e.target.value } : x)))} />
          <input aria-label={t('common.minutes')} className="input" type="number" min={0} value={a.duration_minutes} onChange={(e) => set('interactive_activities', c.interactive_activities.map((x, k) => (k === i ? { ...x, duration_minutes: Number(e.target.value) } : x)))} />
          <textarea aria-label="description" className="input min-h-14 sm:col-span-2" value={a.description} onChange={(e) => set('interactive_activities', c.interactive_activities.map((x, k) => (k === i ? { ...x, description: e.target.value } : x)))} />
        </div>
      )))}
      {section(t('teacher.assessment'), <ol className="list-decimal space-y-2 pl-5 text-sm">{c.assessment_questions.map((q, i) => (
        <li key={i}>{q.question}<ol className="ml-4 list-[upper-alpha] text-slate-300">{q.options.map((o, k) => <li key={k} className={k === q.answer_index ? 'text-emerald-300' : ''}>{o}{k === q.answer_index && ' ✓'}</li>)}</ol></li>
      ))}</ol>)}
      {section(t('teacher.answerKey'), <Lines label={t('teacher.answerKey')} value={c.answer_key} onChange={(v) => set('answer_key', v)} />)}
      {section(t('teacher.misconceptions'), <Lines label={t('teacher.misconceptions')} value={c.misconceptions} onChange={(v) => set('misconceptions', v)} />)}
      {section(t('teacher.notes'), <textarea aria-label={t('teacher.notes')} className="input min-h-24" value={c.teacher_notes} onChange={(e) => set('teacher_notes', e.target.value)} />)}
      <button className="btn-primary" onClick={save}>{saved ? `✓ ${t('common.saved')}` : t('common.save')}</button>
    </div>
  )
}
