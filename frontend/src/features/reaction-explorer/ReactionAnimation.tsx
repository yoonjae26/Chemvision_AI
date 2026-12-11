import { useEffect, useMemo, useRef, useState } from 'react'
import { atomColor, countAtoms } from '../../lib/chem'
import { Formula } from '../../components/ui'

interface Species { formula: string; coefficient: number }
interface Slot { el: string; x: number; y: number }

const W = 760, H = 260

/** Lay out molecules (coefficient copies of each species) across one half of the stage. */
function layout(side: Species[], x0: number, x1: number): { atoms: Slot[]; labels: { f: string; x: number }[] } {
  const mols = side.flatMap((s) => Array.from({ length: Math.min(s.coefficient, 8) }, () => s.formula))
  const atoms: Slot[] = []
  const labels: { f: string; x: number }[] = []
  const cols = Math.min(mols.length, 5)
  const rows = Math.ceil(mols.length / cols)
  mols.forEach((f, i) => {
    const cx = x0 + ((i % cols) + 0.5) * ((x1 - x0) / cols)
    const cy = 30 + (Math.floor(i / cols) + 0.5) * ((H - 60) / rows)
    const counts = Object.entries(countAtoms(f)).flatMap(([el, n]) => Array.from({ length: n }, () => el))
    const ring = Math.max(0, counts.length - 1)
    const r = 9 + Math.sqrt(counts.length) * 6
    counts.forEach((el, k) => {
      if (k === 0 && counts.length > 2) atoms.push({ el, x: cx, y: cy })
      else {
        const idx = counts.length > 2 ? k - 1 : k
        const n = counts.length > 2 ? ring : counts.length
        const a = (idx / n) * Math.PI * 2 - Math.PI / 2
        atoms.push({ el, x: cx + Math.cos(a) * r, y: cy + Math.sin(a) * r })
      }
    })
    if (i < cols) labels.push({ f, x: cx })
  })
  return { atoms, labels }
}

/** Illustrative animation: every atom on the left moves to a place on the right, showing conservation of atoms. */
export default function ReactionAnimation({ reactants, products, replayKey }: { reactants: Species[]; products: Species[]; replayKey: number }) {
  const { left, right, pairs } = useMemo(() => {
    const left = layout(reactants, 10, W / 2 - 40)
    const right = layout(products, W / 2 + 40, W - 10)
    const pool: Record<string, Slot[]> = {}
    right.atoms.forEach((a) => (pool[a.el] ??= []).push(a))
    const pairs = left.atoms.map((a) => ({ from: a, to: pool[a.el]?.shift() ?? a }))
    return { left, right, pairs }
  }, [reactants, products])

  const [p, setP] = useState(0)
  const raf = useRef(0)
  useEffect(() => {
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (reduce) { setP(1); return }
    let start: number | null = null
    const tick = (ts: number) => {
      start ??= ts
      const t = Math.min(1, (ts - start - 600) / 2200)
      setP(Math.max(0, t))
      if (t < 1) raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf.current)
  }, [replayKey, pairs])

  const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2)
  const e = ease(p)
  const spread = Math.sin(Math.PI * p) * 28 // atoms separate mid-way (bonds break → re-form)

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full rounded-lg border border-navy-700 bg-navy-950" role="img"
        aria-label="Animation: atoms of the reactants rearrange into the products; the number of each kind of atom stays the same.">
        <line x1={W / 2} y1={20} x2={W / 2} y2={H - 20} stroke="#1a2d52" strokeDasharray="4 6" />
        <text x={W / 2} y={H / 2} textAnchor="middle" fill="#22d3ee" fontSize="26" opacity={0.6}>→</text>
        {pairs.map(({ from, to }, i) => {
          const x = from.x + (to.x - from.x) * e
          const y = from.y + (to.y - from.y) * e + Math.cos(i * 1.7) * spread
          return (
            <g key={i}>
              <circle cx={x} cy={y} r={from.el === 'H' ? 7 : 10} fill={atomColor(from.el)} stroke="#0a1428" strokeWidth={1.5} />
              <text x={x} y={y + 3.5} textAnchor="middle" fontSize="9" fontWeight="700" fill={['H', 'S', 'Cl', 'F', 'He'].includes(from.el) ? '#0a1428' : '#fff'}>{from.el}</text>
            </g>
          )
        })}
      </svg>
      <div className="mt-1 flex justify-between px-2 text-xs text-slate-400">
        <span className="flex flex-wrap gap-2">{left.labels.map((l, i) => <Formula key={i} f={l.f} />)}</span>
        <span className="flex flex-wrap gap-2">{right.labels.map((l, i) => <Formula key={i} f={l.f} />)}</span>
      </div>
    </div>
  )
}
