import { lazy, Suspense, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../../services/api'
import { getMolecules, getStructure } from '../../services/data'
import { atomColor } from '../../lib/chem'
import type { MoleculeSummary } from '../../types'
import { Badge, ErrorBox, Formula, Note, PageHeader, Spinner, Stat, useApi, useL10n } from '../../components/ui'
import type { MolStyle } from './MoleculeScene'

const MoleculeScene = lazy(() => import('./MoleculeScene'))
const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/đ/g, 'd').replace(/[̀-ͯ]/g, '')

export default function MoleculePage() {
  const { t } = useTranslation()
  const l10n = useL10n()
  const [params, setParams] = useSearchParams()
  const id = params.get('m') ?? 'h2o'
  const [style, setStyle] = useState<MolStyle>('ball_stick')
  const [q, setQ] = useState('')
  const [sel, setSel] = useState<number | null>(null)
  const [labels, setLabels] = useState(false)
  const [rotate, setRotate] = useState(false)
  const list = useApi(getMolecules)
  const st = useApi(() => getStructure(id), [id])
  const detail = useApi(() => api<MoleculeSummary & { composition: { symbol: string; count: number; mass_percent: number }[]; source: { name: string; url?: string; license: string }; structure_note: string; bond_count: number }>(`/molecules/${id}`), [id])

  const filtered = useMemo(() => (list.data ?? []).filter((m) => {
    const f = fold(q.trim())
    return !f || m.formula.toLowerCase().includes(f) || Object.values(m.name).some((n) => fold(n).includes(f))
  }), [list.data, q])

  const choose = (m: string) => { const p = new URLSearchParams(params); p.set('m', m); setParams(p); setSel(null) }
  const s = st.data
  const d = detail.data
  const selBonds = s && sel !== null ? s.bonds.filter((b) => b.a === sel || b.b === sel) : []
  const orderName = (o: number, ionic?: boolean) => (ionic ? t('mol.ionic') : o === 3 ? t('mol.triple') : o === 2 ? t('mol.double') : t('mol.single'))

  return (
    <div>
      <PageHeader title={t('mol.title')} subtitle={t('mol.subtitle')} />
      <div className="grid gap-4 lg:grid-cols-[220px_1fr_300px]">
        <aside className="card !p-2">
          <input aria-label={t('common.search')} className="input mb-2" placeholder={t('mol.searchPlaceholder')} value={q} onChange={(e) => setQ(e.target.value)} />
          {list.loading && <Spinner />}
          <ErrorBox error={list.error} />
          <ul className="max-h-[60vh] space-y-0.5 overflow-y-auto">
            {filtered.map((m) => (
              <li key={m.id}>
                <button onClick={() => choose(m.id)} aria-current={m.id === id}
                  className={`flex w-full items-center justify-between rounded-md px-2 py-1.5 text-left text-sm ${m.id === id ? 'bg-cyan-500/15 text-cyan-100' : 'hover:bg-navy-800'}`}>
                  <span>{l10n(m.name)}</span><Formula f={m.formula} className="text-slate-400" />
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <div role="radiogroup" aria-label={t('mol.style')} className="flex rounded-lg border border-navy-700 p-1">
              {(['ball_stick', 'space_filling', 'stick', 'wireframe'] as MolStyle[]).map((k) => (
                <button key={k} role="radio" aria-checked={style === k} onClick={() => setStyle(k)}
                  className={`rounded-md px-2.5 py-1 text-xs ${style === k ? 'bg-cyan-500 text-navy-950' : 'text-slate-300 hover:bg-navy-800'}`}>{t(`mol.${k}`)}</button>
              ))}
            </div>
            <label className="flex items-center gap-1.5 text-xs text-slate-300"><input type="checkbox" checked={labels} onChange={(e) => setLabels(e.target.checked)} />{t('mol.labels')}</label>
            <label className="flex items-center gap-1.5 text-xs text-slate-300"><input type="checkbox" checked={rotate} onChange={(e) => setRotate(e.target.checked)} />{t('mol.autoRotate')}</label>
          </div>
          <div className="relative h-[min(62vh,560px)] overflow-hidden rounded-xl border border-navy-700">
            {st.loading && <div className="p-4"><Spinner /></div>}
            {s && (
              <Suspense fallback={<div className="p-4"><Spinner /></div>}>
                <MoleculeScene atoms={s.atoms} bonds={s.bonds} style={style} selected={sel} onSelect={setSel} labels={labels} autoRotate={rotate} />
              </Suspense>
            )}
            {s && <div className="pointer-events-none absolute left-3 top-3 flex flex-wrap gap-1.5">
              <Badge tone={s.structure_type === 'illustrative' || s.structure_type === '2d_layout' ? 'orange' : 'cyan'}>{t(`mol.structure_${s.structure_type}`)}</Badge>
            </div>}
          </div>
          <p className="text-xs text-slate-500">{t('trust.modelDisclaimer')} {s?.structure_note}</p>
        </div>

        <aside className="space-y-3">
          {d && (
            <div className="card space-y-3">
              <div>
                <div className="text-lg font-semibold text-white">{l10n(d.name)}</div>
                <Formula f={d.formula} className="text-2xl text-cyan-200" />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <Stat label={t('mol.weight')} value={<>{d.molecular_weight} <span className="text-xs text-slate-400">g/mol</span></>} />
                <Stat label={`${t('mol.atoms')} / ${t('mol.bonds')}`} value={`${d.atom_count} / ${d.bond_count}`} />
              </div>
              <Badge tone="green">{t('trust.engine')}</Badge>
              <p className="text-sm text-slate-300">{l10n(d.description)}</p>
              <div>
                <div className="label">{t('mol.composition')}</div>
                {d.composition.map((c) => (
                  <div key={c.symbol} className="mb-1 flex items-center gap-2 text-xs">
                    <span className="w-6 font-semibold">{c.symbol}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded bg-navy-800" role="img" aria-label={`${c.symbol} ${c.mass_percent}%`}>
                      <div className="h-full" style={{ width: `${c.mass_percent}%`, background: atomColor(c.symbol) }} />
                    </div>
                    <span className="w-14 text-right">{c.mass_percent}%</span>
                  </div>
                ))}
              </div>
              <p className="text-xs text-slate-500">{t('mol.source')}: {d.source.url ? <a className="text-cyan-300 hover:underline" href={d.source.url} target="_blank" rel="noreferrer">{d.source.name}</a> : d.source.name} · {d.source.license}</p>
              <Link className="btn-ai w-full" to={`/tutor?q=${encodeURIComponent(`Explain the structure of ${d.name.en} (${d.formula})`)}`}>✦ {t('mol.explain')}</Link>
            </div>
          )}
          <div className="card">
            <div className="label">{t('mol.selected')}</div>
            {s && sel !== null ? (
              <div className="text-sm">
                <div className="mb-1 font-semibold text-white">{s.atoms[sel].element} #{sel + 1}</div>
                <ul className="space-y-0.5 text-slate-300">
                  {selBonds.map((b, i) => {
                    const other = b.a === sel ? b.b : b.a
                    const pa = s.atoms[sel], pb = s.atoms[other]
                    const len = Math.hypot(pa.x - pb.x, pa.y - pb.y, pa.z - pb.z)
                    return <li key={i}>— {s.atoms[other].element} #{other + 1}: {orderName(b.order, b.ionic)}, {len.toFixed(3)} Å</li>
                  })}
                </ul>
              </div>
            ) : <p className="muted">{t('mol.clickAtom')}</p>}
          </div>
          <Note tone="slate">{t('trust.computed')}: {t('mol.structure_computed_3d')}</Note>
        </aside>
      </div>
    </div>
  )
}
