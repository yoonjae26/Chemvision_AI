import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, post } from '../../services/api'
import { useSession } from '../../stores/session'
import { Badge, Equation, ErrorBox, Field, Formula, Note, PageHeader, Spinner, useApi } from '../../components/ui'
import Beaker from './Beaker'
import type { LabResult, LabSubstance } from './types'

type Amount = { volume_ml: number; concentration: number; mass_g: number }
const DEFAULT: Amount = { volume_ml: 10, concentration: 0.1, mass_g: 1 }
const KINDS = ['acid', 'base', 'salt', 'solid', 'metal', 'water'] as const
const OBS_ICON: Record<string, string> = { precipitate: '↓', gas: '↑', heat: '♨', dissolve: '◌', deposit: '◆', color: '◐' }
const fmt = (x: number | undefined | null, unit = '') => (x == null ? '–' : `${Number(x.toPrecision(4))}${unit ? ' ' + unit : ''}`)

function ReagentCard({ label, value, onChange, amount, setAmount, list }: {
  label: string; value: string; onChange: (f: string) => void; amount: Amount; setAmount: (a: Amount) => void; list: LabSubstance[]
}) {
  const { t } = useTranslation()
  const s = list.find((x) => x.formula === value)
  const id = label.replace(/\W/g, '')
  return (
    <div className="card space-y-2">
      <div className="label">{label}</div>
      <select id={`${id}-sub`} aria-label={label} className="input" value={value} onChange={(e) => onChange(e.target.value)}>
        {KINDS.map((k) => (
          <optgroup key={k} label={t(`lab.kind.${k}`)}>
            {list.filter((x) => x.kind === k).map((x) => <option key={x.formula} value={x.formula}>{x.formula} — {x.name}</option>)}
          </optgroup>
        ))}
      </select>
      {s && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="inline-block h-3 w-3 rounded-full border border-slate-500" style={{ background: s.color ?? 'transparent' }} />
          <span className="text-slate-300">{s.name}</span>
          <Badge tone="slate">{t(`lab.state.${s.state}`)}</Badge>
          {s.hazard && <Badge tone="orange">{t(`lab.hazard.${s.hazard}`)}</Badge>}
        </div>
      )}
      {s && (s.state === 's'
        ? <Field label={t('lab.mass')} id={`${id}-m`}>
            <input id={`${id}-m`} className="input" type="number" min={0.001} max={500} step={0.1} value={amount.mass_g}
              onChange={(e) => setAmount({ ...amount, mass_g: Number(e.target.value) })} />
          </Field>
        : <div className="grid grid-cols-2 gap-2">
            <Field label={t('lab.volume')} id={`${id}-v`}>
              <input id={`${id}-v`} className="input" type="number" min={0.1} max={1000} step={1} value={amount.volume_ml}
                onChange={(e) => setAmount({ ...amount, volume_ml: Number(e.target.value) })} />
            </Field>
            {s.kind !== 'water' && (
              <Field label={t('lab.conc')} id={`${id}-c`}>
                <input id={`${id}-c`} className="input" type="number" min={0.001} max={6} step={0.05} value={amount.concentration}
                  onChange={(e) => setAmount({ ...amount, concentration: Number(e.target.value) })} />
              </Field>
            )}
          </div>)}
    </div>
  )
}

export default function LabPage() {
  const { t } = useTranslation()
  const lang = useSession((s) => s.language)
  const subs = useApi<{ substances: LabSubstance[]; suggested: [string, string][] }>(
    () => api(`/chemistry/lab/substances?language=${lang}`), [lang])
  const [a, setA] = useState('CuSO4')
  const [b, setB] = useState('NaOH')
  const [amA, setAmA] = useState<Amount>(DEFAULT)
  const [amB, setAmB] = useState<Amount>(DEFAULT)
  const [res, setRes] = useState<LabResult | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const [runKey, setRunKey] = useState(0)
  const list = subs.data?.substances ?? []
  const sa = list.find((x) => x.formula === a)
  const sb = list.find((x) => x.formula === b)

  const body = (s: LabSubstance | undefined, am: Amount) =>
    !s ? undefined : s.state === 's' ? { mass_g: am.mass_g } : s.kind === 'water' ? { volume_ml: am.volume_ml }
      : { volume_ml: am.volume_ml, concentration: am.concentration }

  const run = async (x = a, y = b) => {
    setBusy(true); setError(null)
    try {
      const r = await post<LabResult>('/chemistry/lab/mix', {
        a: x, b: y, language: lang,
        amount_a: body(list.find((s) => s.formula === x), amA), amount_b: body(list.find((s) => s.formula === y), amB),
      })
      setRes(r); setRunKey((k) => k + 1)
    } catch (e) { setError(e); setRes(null) } finally { setBusy(false) }
  }
  const change = (side: 'a' | 'b', f: string) => { (side === 'a' ? setA : setB)(f); setRes(null) }
  const q = res?.quantities
  const solidProducts = useMemo(() => q?.products.filter((p) => p.state === 'solid') ?? [], [q])

  return (
    <div className="space-y-4">
      <PageHeader title={t('lab.title')} subtitle={t('lab.sub')} />
      {subs.loading && <Spinner />}
      <ErrorBox error={subs.error} />
      {subs.data && (
        <div className="flex flex-wrap gap-1.5" aria-label={t('lab.suggested')}>
          <span className="label mr-1 self-center">{t('lab.suggested')}:</span>
          {subs.data.suggested.map(([x, y]) => (
            <button key={x + y} className="chip border-navy-600 text-xs hover:border-cyan-400"
              onClick={() => { setA(x); setB(y); run(x, y) }}>
              <Formula f={x} /> + <Formula f={y} />
            </button>
          ))}
        </div>
      )}
      <div className="grid gap-4 lg:grid-cols-[1fr_1.1fr_1fr]">
        <ReagentCard label={t('lab.beaker')} value={a} onChange={(f) => change('a', f)} amount={amA} setAmount={setAmA} list={list} />
        <div className="card flex flex-col items-center gap-3">
          <Beaker a={sa} b={sb} volA={amA.volume_ml} volB={amB.volume_ml} result={res} runKey={runKey} />
          <div className="flex gap-2">
            <button className="btn-ai" disabled={busy || !sa || !sb} onClick={() => run()}>⚗ {t('lab.mix')}</button>
            {res && <button className="btn-ghost" onClick={() => setRunKey((k) => k + 1)}>↻ {t('lab.replay')}</button>}
            {busy && <Spinner />}
          </div>
        </div>
        <ReagentCard label={t('lab.added')} value={b} onChange={(f) => change('b', f)} amount={amB} setAmount={setAmB} list={list} />
      </div>
      <ErrorBox error={error} />

      {res && (
        <div className="grid gap-4 lg:grid-cols-2">
          <section className="card space-y-3" aria-live="polite">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="h2">{t('lab.result')}</h2>
              {res.reaction ? res.types.map((k) => <Badge key={k} tone="cyan">{t(`lab.type.${k}`)}</Badge>)
                : <Badge tone={res.types.includes('unsupported') ? 'orange' : 'slate'}>
                    {t(res.types.includes('unsupported') ? 'lab.type.unsupported' : 'lab.noReaction')}</Badge>}
            </div>
            {res.equation && <div className="rounded-lg bg-navy-900/60 p-3 text-lg"><Equation eq={res.equation} /></div>}
            {res.net_ionic.length > 0 && (
              <div><div className="label">{t('lab.netIonic')}</div>
                {res.net_ionic.map((x) => <div key={x} className="font-mono text-sm text-emerald-200">{x}</div>)}</div>
            )}
            {res.observations.length > 0 && (
              <div><div className="label">{t('lab.observations')}</div>
                <ul className="space-y-1.5 text-sm">{res.observations.map((o, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border border-slate-500 text-xs"
                      style={{ background: o.kind === 'precipitate' || o.kind === 'deposit' ? o.color ?? undefined : undefined,
                        color: o.kind === 'precipitate' ? '#0f172a' : undefined }} aria-hidden>{OBS_ICON[o.kind]}</span>
                    <span>{o.text}{o.test && <span className="block text-xs text-slate-400">{t('lab.test')}: {o.test}</span>}</span>
                  </li>))}</ul></div>
            )}
            <div className="space-y-1 text-sm text-slate-300">{res.explanation.map((x) => <p key={x}>{x}</p>)}</div>
            {res.safety.length > 0 && <Note tone="orange">{res.safety.join(' ')}</Note>}
            <p className="text-xs text-slate-500">{t('lab.verified')}</p>
          </section>

          <section className="card space-y-3">
            <h2 className="h2">{t('lab.amounts')}</h2>
            <table className="w-full text-sm">
              <thead><tr className="text-left text-slate-400"><th>{t('lab.substance')}</th><th>{t('lab.taken')}</th><th>n (mol)</th></tr></thead>
              <tbody>{(['a', 'b'] as const).map((k) => q?.inputs[k] && (
                <tr key={k} className="border-t border-navy-800">
                  <td className="py-1.5"><Formula f={q.inputs[k]!.formula} /></td>
                  <td>{q.inputs[k]!.mass_g != null ? fmt(q.inputs[k]!.mass_g, 'g')
                    : `${fmt(q.inputs[k]!.volume_ml, 'mL')}${q.inputs[k]!.concentration != null ? ` × ${fmt(q.inputs[k]!.concentration, 'mol/L')}` : ''}`}</td>
                  <td>{fmt(q.inputs[k]!.moles)}</td>
                </tr>))}</tbody>
            </table>
            {q && q.products.length > 0 && (
              <table className="w-full text-sm">
                <thead><tr className="text-left text-slate-400"><th>{t('lab.product')}</th><th>n (mol)</th><th>{t('lab.mass')}</th><th>{t('lab.extra')}</th></tr></thead>
                <tbody>{q.products.map((p) => (
                  <tr key={p.formula} className="border-t border-navy-800">
                    <td className="py-1.5"><Formula f={p.formula} /> <span className="text-xs text-slate-400">
                      {p.state === 'solid' ? (solidProducts.includes(p) ? '↓' : '') : p.state === 'gas' ? '↑' : '(aq)'}</span></td>
                    <td>{fmt(p.moles)}</td><td className="font-mono text-emerald-200">{fmt(p.mass_g, 'g')}</td>
                    <td className="text-slate-300">{p.volume_ml != null ? `V = ${fmt(p.volume_ml, 'mL')}` : p.concentration != null ? fmt(p.concentration, 'mol/L') : ''}</td>
                  </tr>))}</tbody>
              </table>
            )}
            <div className="flex flex-wrap gap-1.5 text-xs">
              <Badge tone="slate">{t('lab.totalVolume')}: {fmt(q?.total_volume_ml, 'mL')}</Badge>
              {q?.limiting && <Badge tone="violet">{t('lab.limiting')}: {q.limiting}</Badge>}
              {q?.excess.map((e) => <Badge key={e.formula} tone="orange">{t('lab.excess')}: {e.formula} {fmt(e.moles, 'mol')} ({e.detail})</Badge>)}
              {q?.ph != null && <Badge tone="green">pH ≈ {q.ph}</Badge>}
            </div>
            {q && q.steps.length > 0 && (
              <details open className="text-sm"><summary className="label cursor-pointer">{t('lab.steps')}</summary>
                <ol className="mt-1 list-decimal space-y-1 pl-5 font-mono text-xs text-slate-300">{q.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
              </details>
            )}
            <p className="text-xs text-slate-500">{t('lab.gasNote')}</p>
          </section>
        </div>
      )}
    </div>
  )
}
