import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Classroom, Topic } from '../../types'
import { Badge, PageHeader, Spinner, useApi } from '../../components/ui'

interface Progress {
  items: { topic: string; mastery_score: number; attempts: number }[]
  recommendations: { topic: string; mastery_score: number; misconception_tag: string | null }[]
}

export default function Dashboard() {
  const { t } = useTranslation()
  const { user, language } = useSession()
  const prog = useApi<Progress>(() => api('/progress/me'))
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${language}`), [language])
  const classes = useApi<{ items: Classroom[] }>(async () => {
    const list = await api<{ items: Classroom[] }>('/classrooms')
    const details = await Promise.all(list.items.map((c) => api<Classroom>(`/classrooms/${c.id}`)))
    return { items: details }
  })
  const title = (id: string) => topics.data?.items.find((x) => x.id === id)?.title ?? id.replace(/_/g, ' ')
  const open = (classes.data?.items ?? []).flatMap((c) => (c.assignments ?? []).filter((a) => !a.submission).map((a) => ({ c, a })))

  return (
    <div className="space-y-5">
      <PageHeader title={t('dashboard.hello', { name: user?.display_name })} subtitle={t('app.slogan')} />
      <div className="grid gap-4 lg:grid-cols-3">
        <section className="card lg:col-span-2">
          <h2 className="h2 mb-3">{t('dashboard.weak')}</h2>
          {prog.loading ? <Spinner /> : prog.data?.recommendations.length ? (
            <ul className="space-y-2">
              {prog.data.recommendations.map((r) => (
                <li key={r.topic} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-700 px-3 py-2">
                  <div>
                    <div className="font-medium text-white">{title(r.topic)}</div>
                    {r.misconception_tag && <div className="text-xs text-orange-200">! {t('progress.misconception')}: {r.misconception_tag.replace(/_/g, ' ')}</div>}
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={r.mastery_score < 50 ? 'orange' : 'cyan'}>{t('progress.mastery')} {r.mastery_score}%</Badge>
                    <Link className="btn-ghost" to={`/practice?topic=${r.topic}`}>{t('progress.review')}</Link>
                  </div>
                </li>
              ))}
            </ul>
          ) : <p className="muted">{t('dashboard.noRec')}</p>}
        </section>
        <section className="card">
          <h2 className="h2 mb-3">{t('dashboard.assignments')}</h2>
          {classes.loading ? <Spinner /> : open.length ? (
            <ul className="space-y-2">
              {open.map(({ c, a }) => (
                <li key={a.id}><Link className="block rounded-lg border border-navy-700 px-3 py-2 hover:border-cyan-500/50" to={`/classes/${c.id}/assignments/${a.id}`}>
                  <div className="text-sm font-medium text-white">{a.title}</div>
                  <div className="text-xs text-slate-400">{c.name}{a.due_date && ` · ${t('classes.due')} ${new Date(a.due_date).toLocaleDateString()}`}</div>
                </Link></li>
              ))}
            </ul>
          ) : <p className="muted">{t('dashboard.noAssignments')}</p>}
        </section>
      </div>
      <section>
        <h2 className="h2 mb-3">{t('dashboard.quick')}</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[['/periodic-table', 'periodicTable', '▦'], ['/atom', 'atom', '⚛'], ['/molecules', 'molecules', '⬡'], ['/mole', 'mole', '∑'],
            ['/reactions', 'reactions', '⇄'], ['/tutor', 'tutor', '✦']].map(([to, k, icon]) => (
            <Link key={to} to={to} className="card flex flex-col items-center gap-2 py-5 text-center text-sm hover:border-cyan-500/50">
              <span aria-hidden className="text-2xl text-cyan-300">{icon}</span>{t(`nav.${k}`)}
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
