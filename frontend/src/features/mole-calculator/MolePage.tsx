import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { post } from '../../services/api'
import { sci } from '../../lib/chem'
import type { CalcResult } from '../../types'
import { ErrorBox, Field, Formula, Note, PageHeader, Sci, Spinner } from '../../components/ui'
import StepsCard from './StepsCard'

const ParticleSim = lazy(() => import('./ParticleSim'))
type Tab = 'fromMass' | 'fromMoles' | 'particles' | 'concentration' | 'molarMass'
const AVOGADRO = 6.02214076e23 // display only (legend); all results come from the engine
const QUICK = ['H2O', 'CO2', 'NaCl', 'C6H12O6', 'H2SO4', 'NH3', 'CH4', 'Ca(OH)2']

/** Pick a dot scale so the simulation shows between ~1 and 500 dots. */
function dotScale(moles: number) {
  const scales = [1e-4, 1e-3, 0.01, 0.1, 1, 10, 100, 1000]
  return scales.find((s) => moles / s <= 500) ?? 1000
}

export default function MolePage() {
  const { t } = useTranslation()
  const [tab, setTab] = useState<Tab>('fromMass')
  const [formula, setFormula] = useState('H2O')
  const [mass, setMass] = useState('18')
  const [massUnit, setMassUnit] = useState('g')
  const [moles, setMoles] = useState('1')
  const [amountUnit, setAmountUnit] = useState('mol')
  const [volume, setVolume] = useState('250')
  const [volumeUnit, setVolumeUnit] = useState('mL')
  const [concMode, setConcMode] = useState<'mass' | 'amount'>('mass')
  const [result, setResult] = useState<CalcResult | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  const request = (): [string, object] | null => {
    switch (tab) {
      case 'fromMass': return ['/chemistry/moles/from-mass', { formula, mass: Number(mass), mass_unit: massUnit }]
      case 'fromMoles': return ['/chemistry/mass/from-moles', { formula, moles: Number(moles), amount_unit: amountUnit, mass_unit: massUnit }]
      case 'particles': return ['/chemistry/particles/from-moles', { formula: formula || null, moles: Number(moles), amount_unit: amountUnit }]
      case 'molarMass': return ['/chemistry/molar-mass', { formula }]
      case 'concentration': return ['/chemistry/concentration', concMode === 'mass'
        ? { formula, mass: Number(mass), mass_unit: massUnit, volume: Number(volume), volume_unit: volumeUnit }
        : { moles: Number(moles), amount_unit: amountUnit, volume: Number(volume), volume_unit: volumeUnit, formula: formula || null }]
    }
  }

  const run = async () => {
    const req = request()
    if (!req) return
    setBusy(true)
    try { setResult(await post<CalcResult>(req[0], req[1])); setError(null) } catch (e) { setError(e); setResult(null) } finally { setBusy(false) }
  }

  // Live recalculation (debounced) so students see the particle count respond to inputs.
  useEffect(() => { const id = setTimeout(run, 250); return () => clearTimeout(id) }, // eslint-disable-line react-hooks/exhaustive-deps
    [tab, formula, mass, massUnit, moles, amountUnit, volume, volumeUnit, concMode])

  const n = typeof result?.moles === 'number' ? result.moles : null
  const scale = n ? dotScale(n) : 1
  const dots = n ? Math.max(1, Math.round(n / scale)) : 0
  const sliderMax = useMemo(() => Math.max(100, Number(mass) * 2 || 100), [tab]) // eslint-disable-line react-hooks/exhaustive-deps

  const tabs: Tab[] = ['fromMass', 'fromMoles', 'particles', 'concentration', 'molarMass']
  const needsFormula = tab !== 'particles' && !(tab === 'concentration' && concMode === 'amount')
  const showMass = tab === 'fromMass' || (tab === 'concentration' && concMode === 'mass')
  const showMoles = tab === 'fromMoles' || tab === 'particles' || (tab === 'concentration' && concMode === 'amount')
  const tutorQ = tab === 'fromMass' ? `How many moles are in ${mass} ${massUnit} of ${formula}?`
    : tab === 'fromMoles' ? `What is the mass of ${moles} ${amountUnit} of ${formula}?`
      : tab === 'particles' ? `How many particles are in ${moles} ${amountUnit} of ${formula || 'a substance'}?`
        : tab === 'molarMass' ? `What is the molar mass of ${formula}?` : `What is the concentration of ${concMode === 'mass' ? `${mass} ${massUnit} ${formula}` : `${moles} ${amountUnit}`} in ${volume} ${volumeUnit}?`

  const unitSel = (v: string, set: (x: string) => void, opts: string[], label: string) => (
    <select aria-label={label} className="input !w-24" value={v} onChange={(e) => set(e.target.value)}>{opts.map((o) => <option key={o}>{o}</option>)}</select>
  )

  return (
    <div>
      <PageHeader title={t('mole.title')} subtitle={t('mole.subtitle')} />
      <div role="tablist" className="mb-4 flex flex-wrap gap-1 rounded-xl border border-navy-700 p-1">
        {tabs.map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`rounded-lg px-3 py-1.5 text-sm ${tab === k ? 'bg-cyan-500 text-navy-950' : 'text-slate-300 hover:bg-navy-800'}`}>{t(`mole.${k}`)}</button>
        ))}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="space-y-4">
          <section className="card space-y-3">
            {tab === 'concentration' && (
              <div className="flex gap-2 text-sm" role="radiogroup" aria-label={t('mole.inputMode')}>
                <span className="text-slate-400">{t('mole.inputMode')}:</span>
                {(['mass', 'amount'] as const).map((m) => (
                  <label key={m} className="flex items-center gap-1"><input type="radio" checked={concMode === m} onChange={() => setConcMode(m)} />{m === 'mass' ? t('mole.fromMassMode') : t('mole.fromAmount')}</label>
                ))}
              </div>
            )}
            {(needsFormula || tab === 'particles') && (
              <Field label={`${t('mole.formula')}${tab === 'particles' ? ` (${t('common.optional')})` : ''}`} id="f">
                <input id="f" className="input font-mono" value={formula} onChange={(e) => setFormula(e.target.value)} spellCheck={false} />
                <div className="mt-2 flex flex-wrap gap-1">
                  {QUICK.map((q) => <button key={q} onClick={() => setFormula(q)} className={`chip ${formula === q ? 'border-cyan-400 text-cyan-100' : 'border-navy-600 text-slate-300'}`}><Formula f={q} /></button>)}
                </div>
              </Field>
            )}
            {showMass && (
              <Field label={t('mole.mass')} id="m">
                <div className="flex gap-2">
                  <input id="m" className="input" type="number" min="0" step="any" value={mass} onChange={(e) => setMass(e.target.value)} />
                  {unitSel(massUnit, setMassUnit, ['g', 'mg', 'kg'], t('mole.mass'))}
                </div>
                {tab === 'fromMass' && (
                  <input aria-label={t('mole.slider')} title={t('mole.slider')} className="mt-2 w-full accent-cyan-400" type="range" min="0.5" max={sliderMax} step="0.5"
                    value={Number(mass) || 0} onChange={(e) => setMass(e.target.value)} />
                )}
              </Field>
            )}
            {showMoles && (
              <Field label={t('mole.moles')} id="n">
                <div className="flex gap-2">
                  <input id="n" className="input" type="number" min="0" step="any" value={moles} onChange={(e) => setMoles(e.target.value)} />
                  {unitSel(amountUnit, setAmountUnit, ['mol', 'mmol'], t('mole.moles'))}
                  {tab === 'fromMoles' && unitSel(massUnit, setMassUnit, ['g', 'mg', 'kg'], t('mole.mass'))}
                </div>
              </Field>
            )}
            {tab === 'concentration' && (
              <Field label={t('mole.volume')} id="v">
                <div className="flex gap-2">
                  <input id="v" className="input" type="number" min="0" step="any" value={volume} onChange={(e) => setVolume(e.target.value)} />
                  {unitSel(volumeUnit, setVolumeUnit, ['L', 'mL'], t('mole.volume'))}
                </div>
              </Field>
            )}
            <div className="flex flex-wrap gap-2">
              <button className="btn-primary" onClick={run} disabled={busy}>{t('mole.calculate')}</button>
              <Link className="btn-ai" to={`/tutor?q=${encodeURIComponent(tutorQ)}`}>✦ {t('mole.explainAI')}</Link>
              {busy && <Spinner />}
            </div>
            <ErrorBox error={error} />
          </section>
          {result?.contributions && (
            <section className="card">
              <div className="label">{t('mole.contribution')}</div>
              <table className="w-full text-sm">
                <tbody>
                  {result.contributions.map((c) => (
                    <tr key={c.symbol} className="border-b border-navy-800 last:border-0">
                      <td className="py-1 font-semibold">{c.symbol}</td><td className="text-slate-400">{c.atomic_mass} × {c.count}</td>
                      <td className="text-right">{c.subtotal} g/mol</td><td className="w-20 text-right text-slate-400">{c.mass_percent}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </div>
        <div className="space-y-4">
          {result && <StepsCard r={result} />}
          {n !== null && (
            <section className="card space-y-2">
              <div className="flex items-center justify-between">
                <h2 className="h2">{t('mole.simTitle')}</h2>
                <span className="text-sm text-slate-300"><Sci s={`${sci(n)} mol`} /></span>
              </div>
              <div className="h-72 overflow-hidden rounded-lg border border-navy-700">
                <Suspense fallback={<Spinner />}><ParticleSim count={dots} /></Suspense>
              </div>
              <p className="text-sm text-cyan-100">● × {dots} — {t('mole.simLegend', { scale: sci(scale), particles: sci(scale * AVOGADRO) })}</p>
              <Note>{t('trust.illustrative')}: {t('mole.simNote')}</Note>
            </section>
          )}
        </div>
      </div>
    </div>
  )
}
