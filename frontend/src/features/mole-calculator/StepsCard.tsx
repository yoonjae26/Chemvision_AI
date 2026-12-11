import { useTranslation } from 'react-i18next'
import type { CalcResult } from '../../types'
import { Badge, Sci } from '../../components/ui'

export function StepList({ steps }: { steps: CalcResult['steps'] }) {
  const { t } = useTranslation()
  return (
    <ol className="space-y-2">
      {steps.map((s, i) => (
        <li key={i} className="flex gap-3">
          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-cyan-500/15 text-xs font-semibold text-cyan-200">{i + 1}</span>
          <div className="min-w-0">
            <div className="text-sm text-slate-200">{t(`steps.${s.key.replace('step.', '')}`, { ...s.params, defaultValue: s.description })}</div>
            {s.expression && <div className="mt-0.5 break-words font-mono text-[13px] text-cyan-100"><Sci s={s.expression} /></div>}
          </div>
        </li>
      ))}
    </ol>
  )
}

export default function StepsCard({ r }: { r: CalcResult }) {
  const { t } = useTranslation()
  return (
    <section className="card space-y-4" aria-live="polite">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="label">{t('mole.result')}</div>
          <div className="text-3xl font-bold text-white"><Sci s={r.result.display} /></div>
        </div>
        <Badge tone="green">{t('trust.engine')}</Badge>
      </div>
      <div className="flex flex-wrap gap-3 text-sm">
        <span className="text-slate-400">{t('mole.formulaUsed')}:</span><code className="rounded bg-navy-800 px-2 text-cyan-200">{r.formula_used}</code>
      </div>
      <div><div className="label">{t('mole.steps')}</div><StepList steps={r.steps} /></div>
      {r.warnings?.map((w) => <p key={w.key} className="text-xs text-orange-200">! {w.message}</p>)}
      <p className="text-xs text-slate-500">{t('mole.rounding')}: {r.rounding_policy}</p>
    </section>
  )
}
