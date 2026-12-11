import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'
import type { Element } from '../../types'
import { Badge, Note, Spinner, Stat } from '../../components/ui'
import type { AtomMode, Highlight } from './AtomScene'

const AtomScene = lazy(() => import('./AtomScene'))
const SHELL_NAMES = ['K', 'L', 'M', 'N', 'O', 'P', 'Q']

export default function AtomPanel({ el, height = 'h-[420px]' }: { el: Element; height?: string }) {
  const { t } = useTranslation()
  const [mode, setMode] = useState<AtomMode>('bohr')
  const [hl, setHl] = useState<Highlight>(null)
  const protons = el.atomic_number
  const neutrons = (el.mass_number_common ?? Math.round(el.atomic_mass)) - protons
  const orbitalOk = el.atomic_number <= 18
  const effectiveMode = mode === 'orbital' && !orbitalOk ? 'bohr' : mode

  const toggle = (h: Highlight) => setHl(hl === h ? null : h)
  const part = (h: Exclude<Highlight, null>, label: string, n: number, color: string) => (
    <button onClick={() => toggle(h)} aria-pressed={hl === h}
      className={`flex items-center justify-between rounded-lg border px-3 py-2 text-left text-sm transition ${hl === h ? 'border-cyan-400 bg-cyan-500/10' : 'border-navy-700 hover:border-navy-600'}`}>
      <span className="flex items-center gap-2"><span className="h-3 w-3 rounded-full" style={{ background: color }} aria-hidden />{label}</span>
      <b className="text-white">{n}</b>
    </button>
  )

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className={`relative overflow-hidden rounded-xl border border-navy-700 ${height}`}>
        <Suspense fallback={<div className="p-4"><Spinner /></div>}>
          <AtomScene protons={protons} neutrons={neutrons} shells={el.shells} configFull={el.electron_configuration_full}
            mode={effectiveMode} highlight={hl} />
        </Suspense>
        <div className="pointer-events-none absolute left-3 top-3 flex flex-wrap gap-1.5">
          <Badge tone="orange">{t('trust.simplified')}</Badge>
        </div>
        {mode !== 'orbital' && (
          <div className="pointer-events-none absolute bottom-3 left-3 text-xs text-slate-400">
            {el.shells.map((n, i) => `${SHELL_NAMES[i]}: ${n}`).join(' · ')}
          </div>
        )}
      </div>
      <div className="space-y-3">
        <div role="radiogroup" aria-label={t('atom.model')} className="grid grid-cols-3 gap-1 rounded-lg border border-navy-700 p-1">
          {(['bohr', 'shell', 'orbital'] as AtomMode[]).map((m) => (
            <button key={m} role="radio" aria-checked={mode === m} onClick={() => setMode(m)} disabled={m === 'orbital' && !orbitalOk}
              className={`rounded-md px-2 py-1.5 text-xs ${mode === m ? 'bg-cyan-500 text-navy-950' : 'text-slate-300 hover:bg-navy-800'} disabled:opacity-40`}>
              {t(`atom.${m}`)}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2">
          <Stat label={t('atom.atomicNumber')} value={protons} />
          <Stat label={t('atom.massNumber')} value={protons + neutrons} />
        </div>
        <div className="grid gap-1.5">
          {part('proton', t('atom.protons'), protons, '#ef4444')}
          {part('neutron', t('atom.neutrons'), neutrons, '#94a3b8')}
          {part('electron', t('atom.electrons'), protons, '#22d3ee')}
        </div>
        <p className="text-xs text-slate-400">{t('atom.isotope')}</p>
        <Note>{mode === 'orbital' ? t('atom.orbitalNote') : t('atom.bohrNote')}</Note>
        {!orbitalOk && <p className="text-xs text-slate-500">{t('atom.orbitalUnsupported')}</p>}
        <p className="text-xs text-slate-500">{t('atom.nucleusNote')} {t('trust.modelDisclaimer')}</p>
      </div>
    </div>
  )
}
