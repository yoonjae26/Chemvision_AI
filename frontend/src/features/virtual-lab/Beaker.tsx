import { useEffect, useMemo, useRef, useState } from 'react'
import { Formula } from '../../components/ui'
import type { LabResult, LabSubstance } from './types'

const W = 420, H = 360
const BX = 120, BY = 90, BW = 180, BH = 230 // beaker inner box

/** Seeded pseudo-random so the picture is stable between renders. */
function rng(seed: number) {
  let s = seed
  return () => ((s = (s * 16807) % 2147483647) / 2147483647)
}

function capacity(total: number) {
  return [50, 100, 250, 500, 1000].find((c) => total <= c * 0.8) ?? 1000
}

interface Props {
  a: LabSubstance | undefined
  b: LabSubstance | undefined
  volA: number
  volB: number
  result: LabResult | null
  runKey: number
}

/**
 * Illustrative beaker: B is poured into A, then the predicted observations play out —
 * precipitate settles in its real colour (amount ∝ mass), gas bubbles rise (∝ volume),
 * the solution changes colour, solids dissolve, metal deposits form, a thermometer shows warming.
 */
export default function Beaker({ a, b, volA, volB, result, runKey }: Props) {
  const [t, setT] = useState(result ? 1 : 0) // 0..1 pour+react progress
  const [clock, setClock] = useState(0) // seconds, drives bubbles
  const raf = useRef(0)

  useEffect(() => {
    if (!result) { setT(0); return }
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    let start: number | null = null
    const tick = (ts: number) => {
      start ??= ts
      const s = (ts - start) / 1000
      setClock(s)
      setT(reduce ? 1 : Math.min(1, s / 4))
      if (s < 14) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf.current)
  }, [runKey, result])

  const aLiquid = a && a.state !== 's'
  const bLiquid = b && b.state !== 's'
  const total = (aLiquid ? volA : 0) + (bLiquid ? volB : 0)
  const cap = capacity(Math.max(total, 10))
  const pour = Math.min(1, t / 0.3) // first 30%: pouring
  const react = Math.max(0, (t - 0.25) / 0.75) // then the reaction plays out
  const curVol = (aLiquid ? volA : 0) + (bLiquid ? volB * pour : 0)
  const level = BY + BH - (BH * Math.min(curVol, cap)) / cap

  const obs = result?.observations ?? []
  const q = result?.quantities
  const ppts = obs.filter((o) => o.kind === 'precipitate')
  const gases = obs.filter((o) => o.kind === 'gas')
  const deposit = obs.find((o) => o.kind === 'deposit')
  const heat = obs.some((o) => o.kind === 'heat')

  const startColor = (aLiquid && a?.color) || (bLiquid && b?.color) || null
  const endColor = result ? result.solution_color : startColor
  const liquidColor = mixColor(startColor, endColor, result ? react : 0)

  // precipitate particles: count from total precipitate mass
  const pptMass = (q?.products ?? []).filter((p) => p.state === 'solid' && ppts.some((o) => o.formula === p.formula))
    .reduce((s, p) => s + p.mass_g, 0)
  const particles = useMemo(() => {
    const r = rng(7 + runKey)
    const n = Math.round(Math.min(160, 25 + Math.sqrt(pptMass) * 140))
    return Array.from({ length: ppts.length ? n : 0 }, (_, i) => ({
      x: BX + 10 + r() * (BW - 20), y0: BY + BH * (0.25 + r() * 0.5), r: 1.6 + r() * 2.2,
      color: ppts[i % ppts.length].color ?? '#f8fafc', delay: r() * 0.4, heap: r(),
    }))
  }, [ppts.length, pptMass, runKey]) // eslint-disable-line react-hooks/exhaustive-deps

  // gas bubbles: rate from gas volume
  const gasVol = (q?.products ?? []).filter((p) => p.state === 'gas').reduce((s, p) => s + (p.volume_ml ?? 0), 0)
  const bubbles = useMemo(() => {
    const r = rng(11 + runKey)
    const n = gases.length ? Math.round(Math.min(60, 8 + Math.sqrt(gasVol) * 3)) : 0
    return Array.from({ length: n }, () => ({ x: BX + 20 + r() * (BW - 40), speed: 40 + r() * 60, phase: r() * 5, r: 2 + r() * 3.5 }))
  }, [gases.length, gasVol, runKey])
  const gasFade = Math.max(0, 1 - Math.max(0, clock - 9) / 4) // bubbling slows once the limiting reagent is used up

  // solids (metal pieces / CaCO3 / CuO) sitting at the bottom; shrink when they dissolve
  const solid = a?.state === 's' ? a : b?.state === 's' ? b : undefined
  const solidLeft = solid ? (result?.reaction
    ? Math.max(0.15, (q?.excess.find((e) => e.formula === solid.formula)?.moles ?? 0) /
      Math.max(1e-12, (q?.inputs.a?.formula === solid.formula ? q?.inputs.a?.moles : q?.inputs.b?.moles) ?? 1))
    : 1) : 0
  const solidScale = result?.reaction ? 1 - (1 - solidLeft) * react : 1
  const pieces = useMemo(() => {
    const r = rng(3)
    return Array.from({ length: solid ? 6 : 0 }, () => ({ x: BX + 30 + r() * (BW - 60), w: 14 + r() * 14, h: 8 + r() * 8 }))
  }, [solid?.formula]) // eslint-disable-line react-hooks/exhaustive-deps

  const ticks = [1, 2, 3, 4].map((k) => ({ y: BY + BH - (BH * k) / 5, label: (cap * k) / 5 }))
  const tubeAngle = -70 * Math.sin(Math.min(1, t / 0.3) * Math.PI) // tilt then return

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full max-w-md" role="img"
      aria-label={result ? obs.map((o) => o.text).join(' ') : 'beaker'}>
      <defs>
        <clipPath id="beaker-clip"><rect x={BX} y={BY} width={BW} height={BH} rx={10} /></clipPath>
        <linearGradient id="glass" x1="0" x2="1"><stop offset="0" stopColor="#ffffff22" /><stop offset=".15" stopColor="#ffffff08" />
          <stop offset=".85" stopColor="#ffffff05" /><stop offset="1" stopColor="#ffffff22" /></linearGradient>
      </defs>
      {/* liquid */}
      <g clipPath="url(#beaker-clip)">
        <rect x={BX} y={level} width={BW} height={BY + BH - level} fill={liquidColor ?? '#7dd3fc'} opacity={liquidColor ? 0.55 : 0.18} />
        <rect x={BX} y={level} width={BW} height={2} fill="#ffffff55" />
        {/* solids at the bottom */}
        {pieces.map((p, i) => (
          <rect key={i} x={p.x - (p.w * solidScale) / 2} y={BY + BH - p.h * solidScale - 2} width={p.w * solidScale}
            height={p.h * solidScale} rx={3} fill={solid?.color ?? '#a8a29e'}
            stroke={deposit && react > 0.2 ? deposit.color ?? '#b87333' : '#00000055'} strokeWidth={deposit ? 1 + 2.5 * react : 1} />
        ))}
        {/* precipitate: appears as a cloud, then settles into a layer */}
        {particles.map((p, i) => {
          const k = Math.max(0, Math.min(1, (react - p.delay) / 0.6))
          const yEnd = BY + BH - 4 - p.heap * Math.min(30, 6 + pptMass * 60)
          const y = Math.max(level + 4, p.y0 + (yEnd - p.y0) * k * k)
          return <circle key={i} cx={p.x} cy={y} r={p.r} fill={p.color} opacity={react > p.delay ? 0.95 : 0}
            stroke="#00000033" strokeWidth={0.5} />
        })}
        {/* gas bubbles */}
        {react > 0.05 && bubbles.map((bb, i) => {
          const span = BY + BH - level
          const y = BY + BH - 6 - (((clock - 1) * bb.speed + bb.phase * 60) % Math.max(20, span))
          return <circle key={i} cx={bb.x + Math.sin(clock * 3 + i) * 3} cy={y} r={bb.r} fill="none" stroke="#e0f2fe" strokeWidth={1.2}
            opacity={0.85 * gasFade} />
        })}
      </g>
      {/* gas escaping above the liquid */}
      {react > 0.1 && gases.map((g, i) => (
        <text key={g.formula} x={BX + BW / 2 + (i - (gases.length - 1) / 2) * 70} y={BY - 18 - ((clock * 12) % 30)}
          textAnchor="middle" className="fill-slate-200 text-[13px]" opacity={gasFade * (1 - ((clock * 12) % 30) / 40)}>
          {(g.formula ?? '').replace(/\d/g, (d) => '₀₁₂₃₄₅₆₇₈₉'[+d])} ↑
        </text>
      ))}
      {/* glass */}
      <path d={`M${BX - 6},${BY - 20} L${BX},${BY} L${BX},${BY + BH - 10} Q${BX},${BY + BH} ${BX + 10},${BY + BH}
        L${BX + BW - 10},${BY + BH} Q${BX + BW},${BY + BH} ${BX + BW},${BY + BH - 10} L${BX + BW},${BY - 20}`}
        fill="url(#glass)" stroke="#cbd5e1" strokeWidth={2.5} strokeLinejoin="round" />
      {ticks.map((k) => (
        <g key={k.label}><line x1={BX + BW - 22} x2={BX + BW - 4} y1={k.y} y2={k.y} stroke="#cbd5e1" strokeWidth={1} />
          <text x={BX + BW - 26} y={k.y + 4} textAnchor="end" className="fill-slate-400 text-[10px]">{k.label} mL</text></g>
      ))}
      <text x={BX + 6} y={BY + BH + 22} className="fill-slate-400 text-[11px]">{cap} mL</text>
      {/* pouring test tube with B */}
      {b && (
        <g transform={`translate(${BX + BW - 10}, ${BY - 60}) rotate(${tubeAngle})`} opacity={t >= 1 ? 0.35 : 1}>
          <rect x={-12} y={-70} width={24} height={80} rx={11} fill="#ffffff0d" stroke="#cbd5e1" strokeWidth={2} />
          {b.state !== 's'
            ? <rect x={-10} y={-40 + 40 * pour} width={20} height={Math.max(0, 48 - 40 * pour)} rx={9} fill={b.color ?? '#7dd3fc'} opacity={b.color ? 0.7 : 0.3} />
            : <rect x={-8} y={-4} width={16} height={10} rx={3} fill={b.color ?? '#a8a29e'} opacity={1 - pour} />}
        </g>
      )}
      {b && b.state !== 's' && pour > 0 && pour < 1 && (
        <line x1={BX + BW - 40} y1={BY - 40} x2={BX + BW - 40} y2={level} stroke={b.color ?? '#bae6fd'} strokeWidth={4} opacity={0.6} />
      )}
      {/* thermometer for exothermic neutralisation */}
      {heat && (
        <g transform={`translate(${BX + 28}, ${BY - 40})`}>
          <rect x={-4} y={0} width={8} height={150} rx={4} fill="#1e293b" stroke="#94a3b8" />
          <rect x={-2} y={150 - 40 - 70 * react} width={4} height={40 + 70 * react} fill="#ef4444" />
          <circle cx={0} cy={152} r={7} fill="#ef4444" />
        </g>
      )}
      {/* labels */}
      {a && <foreignObject x={BX} y={BY + BH + 26} width={BW} height={24}>
        <div className="text-center text-xs text-slate-300"><Formula f={a.formula} />{b && <> + <Formula f={b.formula} /></>}</div>
      </foreignObject>}
    </svg>
  )
}

function hexToRgb(h: string) {
  const n = parseInt(h.slice(1, 7), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}

/** Interpolates the solution colour; null = colourless. */
function mixColor(from: string | null, to: string | null, k: number): string | null {
  if (!from && !to) return null
  const f = hexToRgb(from ?? '#dbeafe'), t2 = hexToRgb(to ?? '#dbeafe')
  const c = f.map((v, i) => Math.round(v + (t2[i] - v) * k))
  if (!to && k >= 1) return null
  return `rgb(${c[0]},${c[1]},${c[2]})`
}
