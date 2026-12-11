import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { CATEGORY_COLORS } from '../../lib/chem'
import { post } from '../../services/api'
import { getElement } from '../../services/data'
import { useSession } from '../../stores/session'
import type { TutorResponse } from '../../types'
import { Badge, ElectronConfig, ErrorBox, Markdown, PageHeader, Spinner, useApi, useL10n } from '../../components/ui'
import AtomPanel from '../atom-viewer/AtomPanel'

export default function ElementDetailPage() {
  const { t } = useTranslation()
  const l10n = useL10n()
  const z = Number(useParams().z)
  const { user, language, level } = useSession()
  const { data: e, error, loading } = useApi(() => getElement(z), [z])
  const [ai, setAi] = useState<TutorResponse | null>(null)
  const [aiErr, setAiErr] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  const explain = async () => {
    setBusy(true); setAiErr(null)
    try {
      setAi(await post<TutorResponse>('/ai/tutor/chat', {
        message: `Explain the element ${e?.name.en} (${e?.symbol})`, language, educational_level: level, context: { element: z },
      }))
    } catch (err) { setAiErr(err) } finally { setBusy(false) }
  }

  if (loading) return <Spinner />
  if (error || !e) return <ErrorBox error={error} />
  const k = (v: number | null, unit: string) => (v === null ? '–' : `${v} ${unit}`)
  const rows: [string, React.ReactNode][] = [
    [t('pt.atomicNumber'), e.atomic_number],
    [t('pt.atomicMass'), <>{e.atomic_mass} {e.atomic_mass_is_estimate && <span className="text-xs text-orange-200">({t('pt.estimate')})</span>}</>],
    [t('pt.config'), <ElectronConfig c={e.electron_configuration} />],
    [t('pt.shells'), e.shells.join(' – ')],
    [t('pt.group'), e.group ?? '–'], [t('pt.period'), e.period], [t('pt.block'), e.block],
    [t('pt.oxidation'), e.oxidation_states.length ? e.oxidation_states.map((x) => (x > 0 ? `+${x}` : x)).join(', ') : '–'],
    [t('pt.electronegativity'), e.electronegativity_pauling ?? '–'],
  ]
  const phys: [string, React.ReactNode][] = [
    [t('pt.phase'), t(`phases.${e.phase_stp}`)], [t('pt.density'), k(e.density_g_cm3, 'g/cm³')],
    [t('pt.melting'), k(e.melting_point_k, 'K')], [t('pt.boiling'), k(e.boiling_point_k, 'K')],
    [t('pt.discovery'), e.discovery.ancient ? t('pt.ancient') : `${e.discovery.year ?? '–'}${e.discovery.by ? ` · ${e.discovery.by}` : ''}`],
  ]
  const Table = ({ data }: { data: [string, React.ReactNode][] }) => (
    <dl className="divide-y divide-navy-800 text-sm">
      {data.map(([a, b]) => <div key={a} className="flex justify-between gap-3 py-1.5"><dt className="text-slate-400">{a}</dt><dd className="text-right text-white">{b}</dd></div>)}
    </dl>
  )

  return (
    <div className="space-y-4">
      <Link to="/periodic-table" className="text-sm text-cyan-300 hover:underline">← {t('pt.title')}</Link>
      <PageHeader title={`${e.symbol} — ${l10n(e.name)}`}>
        <Link to={`/atom?z=${z}`} className="btn-ghost">⚛ {t('pt.openAtom')}</Link>
        {z > 1 && <Link to={`/elements/${z - 1}`} className="btn-ghost" aria-label="previous">←</Link>}
        {z < 118 && <Link to={`/elements/${z + 1}`} className="btn-ghost" aria-label="next">→</Link>}
      </PageHeader>
      <div className="flex flex-wrap gap-2">
        <span className={`chip ${CATEGORY_COLORS[e.category]}`}>{t(`categories.${e.category}`)}</span>
        <Badge tone="green">{t('trust.verifiedData')}</Badge>
        <span className="chip border-navy-600 text-slate-300">🇰🇷 {e.name.ko}</span>
        <span className="chip border-navy-600 text-slate-300">🇻🇳 {e.name.vi}</span>
        <span className="chip border-navy-600 text-slate-300">🇬🇧 {e.name.en}</span>
      </div>
      <AtomPanel el={e} />
      <div className="grid gap-4 md:grid-cols-2">
        <section className="card"><h2 className="h2 mb-2">{t('pt.details')}</h2><Table data={rows} /></section>
        <section className="card space-y-3">
          <h2 className="h2">{t('pt.physical')}</h2><Table data={phys} />
          <div><h3 className="label">{t('pt.properties')}</h3><p className="text-sm">{l10n(e.chemical_properties)}</p></div>
        </section>
      </div>
      <section className="card border-violet-500/30">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h2 className="h2 text-violet-200">✦ {t('pt.askAI')}</h2>
          {user ? <button className="btn-ai" onClick={explain} disabled={busy}>{busy ? t('common.generating') : t('pt.askAI')}</button>
            : <Link to="/login" className="btn-ghost">{t('common.loginRequired')}</Link>}
        </div>
        <ErrorBox error={aiErr} />
        {ai && <><Markdown text={ai.answer} /><div className="mt-2 flex flex-wrap gap-1.5">{ai.sources.map((s) => <Badge key={s.id} tone="green">{s.title}</Badge>)}</div></>}
      </section>
    </div>
  )
}
