import { Fragment, useEffect, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiError } from '../services/api'
import { formulaParts } from '../lib/chem'
import type { L10n } from '../types'
import { useSession } from '../stores/session'

/** Chemical formula with proper subscripts: H2O → H₂O. Screen readers get the plain text. */
export function Formula({ f, className = '' }: { f: string; className?: string }) {
  return (
    <span className={`font-medium ${className}`} aria-label={f}>
      {formulaParts(f).map((p, i) => (p.sub ? <sub key={i} aria-hidden>{p.t}</sub> : <span key={i} aria-hidden>{p.t}</span>))}
    </span>
  )
}

/** Equation like "2H2 + O2 -> 2H2O" rendered with subscripts and an arrow. */
export function Equation({ eq, className = '' }: { eq: string; className?: string }) {
  const [l, r] = eq.split('->')
  const side = (s: string) => s.trim().split(/\s*\+\s*/).map((sp, i) => (
    <Fragment key={i}>{i > 0 && <span className="mx-1.5 text-slate-400">+</span>}<Formula f={sp} /></Fragment>
  ))
  return (
    <span className={`inline-flex flex-wrap items-center ${className}`} aria-label={eq}>
      {side(l)}{r !== undefined && <><span className="mx-2 text-cyan-300">→</span>{side(r)}</>}
    </span>
  )
}

/** "6.022 × 10^23" → 6.022 × 10²³ with real superscripts (every occurrence). */
export function Sci({ s }: { s: string | null | undefined }) {
  if (!s) return <>–</>
  const parts = s.split(/10\^(-?\d+)/)
  return <span>{parts.map((p, i) => (i % 2 ? <Fragment key={i}>10<sup>{p}</sup></Fragment> : <Fragment key={i}>{p}</Fragment>))}</span>
}

export function useL10n() {
  const lang = useSession((s) => s.language)
  return (x: L10n | undefined | null) => (x ? x[lang] || x.en : '')
}

type Tone = 'cyan' | 'violet' | 'green' | 'orange' | 'slate' | 'red'
const TONES: Record<Tone, string> = {
  cyan: 'border-cyan-400/50 bg-cyan-400/10 text-cyan-200',
  violet: 'border-violet-400/50 bg-violet-400/10 text-violet-200',
  green: 'border-emerald-400/50 bg-emerald-400/10 text-emerald-200',
  orange: 'border-orange-400/50 bg-orange-400/10 text-orange-200',
  slate: 'border-slate-500/50 bg-slate-500/10 text-slate-300',
  red: 'border-red-400/50 bg-red-400/10 text-red-200',
}
const ICONS: Record<Tone, string> = { cyan: '◆', violet: '✦', green: '✓', orange: '!', slate: '•', red: '✕' }

/** Badge that always carries an icon + text, so meaning never depends on color alone. */
export function Badge({ tone = 'slate', children, title }: { tone?: Tone; children: ReactNode; title?: string }) {
  return <span title={title} className={`chip ${TONES[tone]}`}><span aria-hidden>{ICONS[tone]}</span>{children}</span>
}

export function Note({ tone = 'orange', children }: { tone?: Tone; children: ReactNode }) {
  return (
    <div role="note" className={`flex gap-2 rounded-lg border px-3 py-2 text-xs leading-relaxed ${TONES[tone]}`}>
      <span aria-hidden className="mt-px font-bold">{ICONS[tone]}</span><div>{children}</div>
    </div>
  )
}

export function Spinner({ label }: { label?: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-2 text-sm text-slate-400">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-cyan-400 border-t-transparent" aria-hidden />
      {label}
    </span>
  )
}

export function ErrorBox({ error }: { error: unknown }) {
  const { t } = useTranslation()
  if (!error) return null
  let msg = t('errors.generic')
  if (error instanceof ApiError) {
    const key = `errors.${error.code}`
    msg = t(key, { defaultValue: '' }) || error.message || msg
    const fields = (error.details?.fields as { field: string; message: string }[] | undefined) ?? []
    if (fields.length) msg += ' ' + fields.map((f) => `${f.field}: ${f.message}`).join('; ')
  } else if (error instanceof Error) msg = error.message
  return <div role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-200">✕ {msg}</div>
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="h1">{title}</h1>
        {subtitle && <p className="muted mt-1">{subtitle}</p>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  )
}

export function Field({ label, children, hint, id }: { label: string; children: ReactNode; hint?: string; id?: string }) {
  return (
    <div>
      <label className="label" htmlFor={id}>{label}</label>
      {children}
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  )
}

/** Minimal, safe markdown: **bold**, `code`, numbered/bullet lists, paragraphs. No HTML injection. */
export function Markdown({ text }: { text: string }) {
  const inline = (s: string, k: number) =>
    s.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((seg, i) => {
      if (seg.startsWith('**') && seg.endsWith('**')) return <strong key={`${k}-${i}`}>{seg.slice(2, -2)}</strong>
      if (seg.startsWith('`') && seg.endsWith('`')) return <code key={`${k}-${i}`}>{seg.slice(1, -1)}</code>
      return <Fragment key={`${k}-${i}`}>{seg.replace(/×\s?10\^(-?\d+)/g, (_m, e) => `× 10${toSup(e)}`)}</Fragment>
    })
  const blocks = text.split(/\n{2,}/)
  return (
    <div className="prose-chem text-sm leading-relaxed">
      {blocks.map((b, bi) => {
        const lines = b.split('\n')
        const listLines = lines.filter((l) => /^\s*(\d+\.|[-•])\s+/.test(l))
        if (listLines.length && listLines.length >= lines.length - 1) {
          const head = lines.length - listLines.length === 1 ? lines[0] : null
          const ordered = /^\s*\d+\./.test(listLines[0])
          const items = listLines.map((l, i) => <li key={i}>{inline(l.replace(/^\s*(\d+\.|[-•])\s+/, ''), i)}</li>)
          return <div key={bi}>{head && <p>{inline(head, -1)}</p>}{ordered ? <ol>{items}</ol> : <ul>{items}</ul>}</div>
        }
        return <p key={bi}>{lines.map((l, i) => <Fragment key={i}>{i > 0 && <br />}{inline(l, i)}</Fragment>)}</p>
      })}
    </div>
  )
}

const SUP: Record<string, string> = { '-': '⁻', '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹' }
const toSup = (s: string) => s.split('').map((c) => SUP[c] ?? c).join('')

/** Data-fetching hook with loading/error state. */
export function useApi<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<unknown>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  useEffect(() => {
    let alive = true
    setLoading(true)
    fn().then((d) => { if (alive) { setData(d); setError(null) } })
      .catch((e) => { if (alive) setError(e) })
      .finally(() => { if (alive) setLoading(false) })
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { data, error, loading, reload: () => setTick((x) => x + 1), setData }
}

export function Select<T extends string>({ value, onChange, options, id, label }: {
  value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; id?: string; label?: string
}) {
  return (
    <select id={id} aria-label={label} className="input" value={value} onChange={(e) => onChange(e.target.value as T)}>
      {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
    </select>
  )
}

export function Stat({ label, value, tone = 'text-white' }: { label: string; value: ReactNode; tone?: string }) {
  return (
    <div className="rounded-lg border border-navy-700 bg-navy-950/50 px-3 py-2">
      <div className="text-[11px] uppercase tracking-wide text-slate-400">{label}</div>
      <div className={`mt-0.5 text-lg font-semibold ${tone}`}>{value}</div>
    </div>
  )
}

/** Electron configuration with superscript electron counts: "[He] 2s2 2p4" → [He] 2s² 2p⁴. */
export function ElectronConfig({ c }: { c: string }) {
  return (
    <span aria-label={c}>
      {c.split(/\s+/).map((tok, i) => {
        const m = tok.match(/^(\d+[spdf])(\d+)$/)
        return <Fragment key={i}>{i > 0 && ' '}{m ? <>{m[1]}<sup>{m[2]}</sup></> : tok}</Fragment>
      })}
    </span>
  )
}
