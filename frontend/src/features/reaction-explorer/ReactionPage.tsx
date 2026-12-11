import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import { post } from '../../services/api'
import { getReactions } from '../../services/data'
import type { BalanceResult } from '../../types'
import { Badge, Equation, ErrorBox, Formula, Note, PageHeader, Spinner, useApi, useL10n } from '../../components/ui'
import { StepList } from '../mole-calculator/StepsCard'
import ReactionAnimation from './ReactionAnimation'

interface Stoich {
  species: { formula: string; role: string; coefficient: number; moles: number; molar_mass_g_mol: number; mass_g: number }[]
  steps: BalanceResult['steps'] & { display: string | null; value: number | null; unit: string; params: Record<string, string> }[]
}

export default function ReactionPage() {
  const { t } = useTranslation()
  const l10n = useL10n()
  const [params, setParams] = useSearchParams()
  const [input, setInput] = useState(params.get('eq') ?? 'Fe + O2 -> Fe2O3')
  const [res, setRes] = useState<BalanceResult | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const [replay, setReplay] = useState(0)
  const [known, setKnown] = useState('')
  const [amount, setAmount] = useState('10')
  const [unit, setUnit] = useState('g')
  const [st, setSt] = useState<Stoich | null>(null)
  const [stErr, setStErr] = useState<unknown>(null)
  const lib = useApi(getReactions)

  const balance = async (eq = input) => {
    setBusy(true); setError(null); setSt(null)
    try {
      const r = await post<BalanceResult>('/chemistry/equation/balance', { equation: eq })
      setRes(r); setKnown(r.reactants[0]?.formula ?? ''); setReplay((x) => x + 1)
      const p = new URLSearchParams(params); p.set('eq', eq); setParams(p, { replace: true })
    } catch (e) { setError(e); setRes(null) } finally { setBusy(false) }
  }
  useEffect(() => { balance() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const stoich = async () => {
    if (!res) return
    setStErr(null)
    try { setSt(await post<Stoich>('/chemistry/stoichiometry', { equation: res.balanced_equation, known_formula: known, amount: Number(amount), unit })) }
    catch (e) { setStErr(e); setSt(null) }
  }

  const types = [...new Set((lib.data ?? []).map((r) => r.type))]
  const allSpecies = res ? [...res.reactants, ...res.products] : []

  return (
    <div>
      <PageHeader title={t('rx.title')} subtitle={t('rx.subtitle')} />
      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div className="space-y-4">
          <form className="card flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); balance() }}>
            <label htmlFor="eq" className="sr-only">{t('rx.input')}</label>
            <input id="eq" className="input flex-1 font-mono" value={input} onChange={(e) => setInput(e.target.value)} placeholder={t('rx.placeholder')} spellCheck={false} />
            <button className="btn-primary" disabled={busy}>{t('rx.balance')}</button>
            {busy && <Spinner />}
          </form>
          <ErrorBox error={error} />
          {res && (
            <>
              <section className="card space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="label">{t('rx.balanced')}</div>
                  <div className="flex flex-wrap gap-1.5">
                    <Badge tone="green">{t('trust.engine')}</Badge>
                    {res.validity.chemically_verified ? <Badge tone="green">{t('rx.verified')}</Badge> : <Badge tone="orange">{t('rx.notVerified')}</Badge>}
                  </div>
                </div>
                <Equation eq={res.balanced_equation} className="text-2xl text-white" />
                <p className="text-sm text-slate-300">{res.given_coefficients_balanced ? `✓ ${t('rx.givenBalanced')}` : `✎ ${t('rx.givenNotBalanced')}`}</p>
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="text-slate-400">{t('rx.classification')}:</span>
                  <b className="text-white">{t(`rx.types.${res.classification.type}`)}</b>
                  <span className="text-xs text-slate-500">({t(`rx.method_${res.classification.method}`)})</span>
                </div>
                {res.library_reaction && (
                  <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3 text-sm">
                    <b className="text-emerald-200">{l10n(res.library_reaction.name)}</b>
                    <p className="mt-1">{l10n(res.library_reaction.explanation)}</p>
                    <p className="mt-1 text-xs text-slate-400">{t('rx.conditions')}: {l10n(res.library_reaction.conditions)}</p>
                  </div>
                )}
                <Note>{res.validity.note}</Note>
              </section>
              <section className="card">
                <div className="mb-2 flex items-center justify-between"><h2 className="h2">{t('rx.animation')}</h2>
                  <button className="btn-ghost" onClick={() => setReplay((x) => x + 1)}>↻ {t('rx.replay')}</button></div>
                <ReactionAnimation reactants={res.reactants} products={res.products} replayKey={replay} />
                <p className="mt-2 text-xs text-orange-200">! {t('trust.illustrative')}: {t('rx.animNote')}</p>
              </section>
              <div className="grid gap-4 md:grid-cols-2">
                <section className="card">
                  <h2 className="h2 mb-2">{t('rx.atomBalance')}</h2>
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-slate-400"><th>{t('rx.element')}</th><th className="text-right">{t('rx.left')}</th><th className="text-right">{t('rx.right')}</th><th /></tr></thead>
                    <tbody>{res.atom_balance.map((a) => (
                      <tr key={a.element} className="border-t border-navy-800"><td className="py-1 font-semibold">{a.element}</td><td className="text-right">{a.left}</td><td className="text-right">{a.right}</td><td className="text-right text-emerald-300">{a.left === a.right ? '✓' : '✕'}</td></tr>
                    ))}</tbody>
                  </table>
                </section>
                <section className="card"><h2 className="h2 mb-2">{t('rx.steps')}</h2><StepList steps={res.steps.map((s) => ({ ...s, value: null, display: null, unit: '', params: {} }))} /></section>
              </div>
              <section className="card space-y-3">
                <h2 className="h2">{t('rx.stoich')}</h2>
                <div className="flex flex-wrap items-end gap-2">
                  <div><label className="label" htmlFor="kn">{t('rx.known')}</label>
                    <select id="kn" className="input" value={known} onChange={(e) => setKnown(e.target.value)}>{allSpecies.map((s) => <option key={s.formula}>{s.formula}</option>)}</select></div>
                  <div><label className="label" htmlFor="am">{t('rx.amount')}</label>
                    <input id="am" className="input !w-28" type="number" min="0" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} /></div>
                  <select aria-label="unit" className="input !w-24" value={unit} onChange={(e) => setUnit(e.target.value)}>{['g', 'mg', 'kg', 'mol', 'mmol'].map((u) => <option key={u}>{u}</option>)}</select>
                  <button className="btn-primary" onClick={stoich}>{t('rx.compute')}</button>
                </div>
                <ErrorBox error={stErr} />
                {st && (
                  <table className="w-full text-sm">
                    <thead><tr className="text-left text-slate-400"><th>{t('mole.formula')}</th><th>{t('rx.role')}</th><th className="text-right">{t('rx.moles')}</th><th className="text-right">{t('rx.massG')}</th></tr></thead>
                    <tbody>{st.species.map((s) => (
                      <tr key={s.formula} className="border-t border-navy-800"><td className="py-1"><Formula f={s.formula} /></td><td className="text-slate-400">{t(`rx.${s.role}`)}</td>
                        <td className="text-right">{s.moles}</td><td className="text-right">{s.mass_g}</td></tr>
                    ))}</tbody>
                  </table>
                )}
              </section>
            </>
          )}
        </div>
        <aside className="card !p-3">
          <h2 className="h2 mb-2">{t('rx.library')}</h2>
          {lib.loading && <Spinner />}
          {types.map((ty) => (
            <div key={ty} className="mb-3">
              <div className="label">{t(`rx.types.${ty}`)}</div>
              <ul className="space-y-1">
                {lib.data!.filter((r) => r.type === ty).map((r) => (
                  <li key={r.id}>
                    <button className="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-navy-800" onClick={() => { setInput(r.equation); balance(r.equation) }}>
                      <div className="text-slate-200">{l10n(r.name)}</div>
                      <Equation eq={r.equation} className="text-xs text-slate-400" />
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
          <Link className="btn-ai mt-2 w-full" to={`/tutor?q=${encodeURIComponent(`Balance ${input}`)}`}>✦ {t('tutor.title')}</Link>
        </aside>
      </div>
    </div>
  )
}
