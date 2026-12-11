import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api, post } from '../../services/api'
import type { Classroom } from '../../types'
import { Badge, ErrorBox, PageHeader, Spinner, useApi } from '../../components/ui'

export default function StudentClassesPage() {
  const { t } = useTranslation()
  const [code, setCode] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState<unknown>(null)
  const list = useApi<Classroom[]>(async () => {
    const r = await api<{ items: Classroom[] }>('/classrooms')
    return Promise.all(r.items.map((c) => api<Classroom>(`/classrooms/${c.id}`)))
  })

  const join = async () => {
    setError(null); setMsg('')
    try { const c = await post<Classroom>('/classrooms/join', { code }); setMsg(t('classes.joined', { name: c.name })); setCode(''); list.reload() }
    catch (e) { setError(e) }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <PageHeader title={t('classes.title')} />
      <form className="card flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); join() }}>
        <div className="flex-1"><label className="label" htmlFor="code">{t('classes.joinCode')}</label>
          <input id="code" className="input uppercase tracking-widest" value={code} onChange={(e) => setCode(e.target.value)} required minLength={4} /></div>
        <button className="btn-primary">{t('classes.join')}</button>
      </form>
      {msg && <p className="text-sm text-emerald-300" role="status">✓ {msg}</p>}
      <ErrorBox error={error} />
      {list.loading && <Spinner />}
      {list.data?.length === 0 && <p className="muted">{t('classes.noClasses')}</p>}
      {list.data?.map((c) => (
        <section key={c.id} className="card">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h2 className="h2">{c.name}</h2>
            <span className="text-xs text-slate-400">{t('classes.teacher')}: {c.teacher} · {t(`levels.${c.educational_level}`)}</span>
          </div>
          <div className="label">{t('classes.assignments')}</div>
          {c.assignments?.length ? (
            <ul className="space-y-1.5">
              {c.assignments.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-700 px-3 py-2">
                  <div>
                    <div className="text-sm font-medium text-white">{a.title}</div>
                    <div className="text-xs text-slate-400">{a.question_count} Q{a.due_date && ` · ${t('classes.due')} ${new Date(a.due_date).toLocaleDateString()}`}</div>
                  </div>
                  {a.submission
                    ? <div className="flex items-center gap-2"><Badge tone="green">{t('classes.submitted')} · {a.submission.score}%</Badge><Link className="btn-ghost" to={`/classes/${c.id}/assignments/${a.id}`}>{t('classes.review')}</Link></div>
                    : <Link className="btn-primary" to={`/classes/${c.id}/assignments/${a.id}`}>{t('classes.take')}</Link>}
                </li>
              ))}
            </ul>
          ) : <p className="muted">{t('common.none')}</p>}
        </section>
      ))}
    </div>
  )
}
