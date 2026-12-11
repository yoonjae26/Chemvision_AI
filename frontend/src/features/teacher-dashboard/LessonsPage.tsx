import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { api, del, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Language, Lesson, Level, Topic } from '../../types'
import { Badge, ErrorBox, Field, PageHeader, Spinner, useApi } from '../../components/ui'

export default function LessonsPage() {
  const { t } = useTranslation()
  const nav = useNavigate()
  const s = useSession()
  const [topic, setTopic] = useState('mole_concept')
  const [custom, setCustom] = useState('')
  const [level, setLevel] = useState<Level>(s.level)
  const [lang, setLang] = useState<Language>(s.language)
  const [duration, setDuration] = useState(45)
  const [objectives, setObjectives] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${s.language}`), [s.language])
  const list = useApi<{ items: Lesson[] }>(() => api('/teacher/lessons'))

  const generate = async () => {
    setBusy(true); setError(null)
    try {
      const l = await post<Lesson>('/teacher/lessons/generate', {
        topic: custom.trim() || topic, educational_level: level, language: lang, duration_minutes: duration,
        learning_objectives: objectives.split('\n').map((x) => x.trim()).filter(Boolean),
      })
      nav(`/teacher/lessons/${l.id}`)
    } catch (e) { setError(e) } finally { setBusy(false) }
  }

  return (
    <div className="space-y-4">
      <PageHeader title={t('teacher.lessonTitle')} subtitle={t('teacher.lessonSub')} />
      <section className="card grid gap-3 md:grid-cols-2">
        <Field label={t('teacher.topic')} id="tp">
          <select id="tp" className="input" value={topic} onChange={(e) => setTopic(e.target.value)}>
            {topics.data?.items.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}
          </select>
        </Field>
        <Field label={t('teacher.customTopic')} id="ct" hint={t('common.optional')}><input id="ct" className="input" value={custom} onChange={(e) => setCustom(e.target.value)} maxLength={200} /></Field>
        <div className="grid grid-cols-3 gap-2">
          <Field label={t('common.level')} id="lv"><select id="lv" className="input" value={level} onChange={(e) => setLevel(e.target.value as Level)}>
            {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}</select></Field>
          <Field label={t('common.language')} id="lg"><select id="lg" className="input" value={lang} onChange={(e) => setLang(e.target.value as Language)}>
            {(['ko', 'vi', 'en'] as Language[]).map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}</select></Field>
          <Field label={t('teacher.duration')} id="du"><input id="du" className="input" type="number" min={10} max={240} value={duration} onChange={(e) => setDuration(Number(e.target.value))} /></Field>
        </div>
        <Field label={t('teacher.objectives')} id="ob" hint={t('teacher.objectivesHint')}><textarea id="ob" className="input min-h-20" value={objectives} onChange={(e) => setObjectives(e.target.value)} /></Field>
        <div className="md:col-span-2 flex items-center gap-3">
          <button className="btn-ai" onClick={generate} disabled={busy}>✦ {busy ? t('common.generating') : t('common.generate')}</button>
          {busy && <Spinner />}
        </div>
        <div className="md:col-span-2"><ErrorBox error={error} /></div>
      </section>
      <section className="card">
        <h2 className="h2 mb-2">{t('teacher.myLessons')}</h2>
        {list.loading && <Spinner />}
        {list.data?.items.length === 0 && <p className="muted">{t('common.none')}</p>}
        <ul className="divide-y divide-navy-800">
          {list.data?.items.map((l) => (
            <li key={l.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <Link to={`/teacher/lessons/${l.id}`} className="min-w-0 flex-1 hover:text-cyan-200">
                <div className="truncate text-sm font-medium text-white">{l.content.lesson_title}</div>
                <div className="text-xs text-slate-400">{t(`levels.${l.educational_level}`)} · {t(`langs.${l.language}`)} · {new Date(l.created_at).toLocaleString()}</div>
              </Link>
              <Badge tone={l.status === 'published' ? 'green' : 'slate'}>{t(`teacher.status.${l.status}`)}</Badge>
              <button className="btn-danger" onClick={async () => { await del(`/teacher/lessons/${l.id}`); list.reload() }}>{t('common.delete')}</button>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
