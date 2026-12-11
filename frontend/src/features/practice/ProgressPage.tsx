import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Topic } from '../../types'
import { Badge, ErrorBox, PageHeader, Spinner, useApi } from '../../components/ui'

interface P {
  items: { topic: string; mastery_score: number; attempts: number; correct: number; misconceptions: Record<string, number>; last_activity_at: string }[]
  recommendations: { topic: string; mastery_score: number; misconception_tag: string | null }[]
}

export default function ProgressPage() {
  const { t } = useTranslation()
  const language = useSession((s) => s.language)
  const { data, error, loading } = useApi<P>(() => api('/progress/me'))
  const topics = useApi<{ items: Topic[] }>(() => api(`/topics?language=${language}`), [language])
  const title = (id: string) => topics.data?.items.find((x) => x.id === id)?.title ?? id.replace(/_/g, ' ')

  return (
    <div className="mx-auto max-w-4xl space-y-4">
      <PageHeader title={t('progress.title')} />
      {loading && <Spinner />}
      <ErrorBox error={error} />
      {data && data.items.length === 0 && <p className="muted">{t('progress.noData')}</p>}
      {data && data.items.length > 0 && (
        <>
          <section className="card">
            <h2 className="h2 mb-3">{t('progress.chartLabel')}</h2>
            <ul className="space-y-3">
              {[...data.items].sort((a, b) => a.mastery_score - b.mastery_score).map((p) => (
                <li key={p.topic}>
                  <div className="mb-1 flex justify-between text-sm">
                    <span className="text-white">{title(p.topic)}</span>
                    <span className="text-slate-400">{t('progress.mastery')} <b className="text-white">{p.mastery_score}</b> · {t('progress.accuracy')} {Math.round((100 * p.correct) / p.attempts)}% · {p.attempts} {t('progress.attempts')}</span>
                  </div>
                  <div className="h-3 overflow-hidden rounded-full bg-navy-800" role="progressbar" aria-valuenow={p.mastery_score} aria-valuemin={0} aria-valuemax={100} aria-label={title(p.topic)}>
                    <div className={`h-full ${p.mastery_score >= 80 ? 'bg-emerald-400' : p.mastery_score >= 50 ? 'bg-cyan-400' : 'bg-orange-400'}`} style={{ width: `${p.mastery_score}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          </section>
          <section className="card">
            <h2 className="h2 mb-3">{t('progress.recommendations')}</h2>
            {data.recommendations.length === 0 ? <p className="muted">✓</p> : (
              <ul className="space-y-2">
                {data.recommendations.map((r) => (
                  <li key={r.topic} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-navy-700 px-3 py-2">
                    <div>
                      <div className="font-medium text-white">{title(r.topic)}</div>
                      {r.misconception_tag && <div className="text-xs text-orange-200">{t('progress.misconception')}: {r.misconception_tag.replace(/_/g, ' ')}</div>}
                    </div>
                    <div className="flex gap-2"><Badge tone="orange">{r.mastery_score}</Badge>
                      <Link className="btn-ghost" to={`/practice?topic=${r.topic}`}>{t('progress.review')}</Link>
                      <Link className="btn-ai" to={`/tutor?q=${encodeURIComponent(`Explain ${title(r.topic)}`)}`}>✦</Link></div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
    </div>
  )
}
