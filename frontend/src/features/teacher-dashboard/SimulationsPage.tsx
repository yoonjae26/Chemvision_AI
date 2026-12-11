import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { PageHeader } from '../../components/ui'

const SIMS: [string, string, string][] = [
  ['periodic_table', '/periodic-table', '▦'], ['atom_viewer', '/atom', '⚛'], ['molecule_viewer', '/molecules', '⬡'],
  ['mole_simulation', '/mole', '∑'], ['reaction_explorer', '/reactions', '⇄'],
]

export default function SimulationsPage() {
  const { t } = useTranslation()
  return (
    <div>
      <PageHeader title={t('teacher.simTitle')} subtitle={t('teacher.simSub')} />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {SIMS.map(([id, to, icon]) => (
          <div key={id} className="card flex flex-col gap-3">
            <div className="flex items-center gap-3"><span aria-hidden className="text-3xl text-cyan-300">{icon}</span><h2 className="h2">{t(`sims.${id}`)}</h2></div>
            <p className="muted flex-1">{t(`sims.d_${id}`)}</p>
            <div className="flex gap-2">
              <Link className="btn-ghost" to={to}>{t('common.open')}</Link>
              <Link className="btn-primary" to={`${to}?present=1`}>⛶ {t('nav.present')}</Link>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
