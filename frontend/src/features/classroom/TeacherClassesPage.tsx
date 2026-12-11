import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Classroom, Level } from '../../types'
import { ErrorBox, PageHeader, Spinner, useApi } from '../../components/ui'

export default function TeacherClassesPage() {
  const { t } = useTranslation()
  const lvl = useSession((s) => s.level)
  const [name, setName] = useState('')
  const [level, setLevel] = useState<Level>(lvl)
  const [error, setError] = useState<unknown>(null)
  const list = useApi<{ items: Classroom[] }>(() => api('/classrooms'))

  const create = async () => {
    setError(null)
    try { await post('/classrooms', { name, educational_level: level }); setName(''); list.reload() } catch (e) { setError(e) }
  }

  return (
    <div className="space-y-4">
      <PageHeader title={t('teacher.classTitle')} />
      <form className="card flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); create() }}>
        <div className="flex-1"><label className="label" htmlFor="cn">{t('teacher.className')}</label>
          <input id="cn" className="input" value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} /></div>
        <select aria-label={t('common.level')} className="input !w-auto" value={level} onChange={(e) => setLevel(e.target.value as Level)}>
          {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}
        </select>
        <button className="btn-primary">+ {t('teacher.createClass')}</button>
      </form>
      <ErrorBox error={error} />
      {list.loading && <Spinner />}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {list.data?.items.map((c) => (
          <Link key={c.id} to={`/teacher/classes/${c.id}`} className="card hover:border-cyan-500/50">
            <div className="h2">{c.name}</div>
            <div className="mt-1 text-sm text-slate-400">{t(`levels.${c.educational_level}`)} · {c.student_count} {t('teacher.students')}</div>
            <div className="mt-3 text-xs text-slate-400">{t('teacher.joinCodeHint')}: <span className="font-mono text-lg tracking-widest text-cyan-200">{c.join_code}</span></div>
          </Link>
        ))}
      </div>
    </div>
  )
}
