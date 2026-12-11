import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router-dom'
import { getElements } from '../../services/data'
import { ElectronConfig, ErrorBox, PageHeader, Spinner, useApi, useL10n } from '../../components/ui'
import AtomPanel from './AtomPanel'

export default function AtomPage() {
  const { t } = useTranslation()
  const l10n = useL10n()
  const [params, setParams] = useSearchParams()
  const z = Number(params.get('z') ?? 6)
  const { data, error, loading } = useApi(getElements)
  const el = data?.find((e) => e.atomic_number === z)

  return (
    <div>
      <PageHeader title={t('atom.title')} subtitle={t('atom.subtitle')}>
        <label className="sr-only" htmlFor="el">{t('atom.select')}</label>
        <select id="el" className="input !w-64" value={z} onChange={(e) => { const p = new URLSearchParams(params); p.set('z', e.target.value); setParams(p) }}>
          {data?.map((e) => <option key={e.atomic_number} value={e.atomic_number}>{e.atomic_number}. {e.symbol} — {l10n(e.name)}</option>)}
        </select>
      </PageHeader>
      {loading && <Spinner />}
      <ErrorBox error={error} />
      {el && (
        <>
          <div className="mb-3 flex flex-wrap items-baseline gap-3">
            <span className="text-3xl font-bold text-white">{el.symbol}</span>
            <span className="text-lg text-slate-200">{l10n(el.name)}</span>
            <span className="text-sm text-slate-400">{t('pt.config')}: <ElectronConfig c={el.electron_configuration} /></span>
          </div>
          <AtomPanel el={el} height="h-[min(70vh,620px)]" />
        </>
      )}
    </div>
  )
}
