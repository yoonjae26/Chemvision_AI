/** Display helpers for chemistry notation (formatting only — no calculations here). */

// CPK-style colors (Jmol palette) for common elements; others fall back by category.
export const CPK: Record<string, string> = {
  H: '#ffffff', C: '#909090', N: '#3050f8', O: '#ff0d0d', F: '#90e050', Cl: '#1ff01f', Br: '#a62929', I: '#940094',
  S: '#ffff30', P: '#ff8000', Na: '#ab5cf2', K: '#8f40d4', Mg: '#8aff00', Ca: '#3dff00', Fe: '#e06633', Cu: '#c88033',
  Zn: '#7d80b0', Al: '#bfa6a6', Si: '#f0c8a0', He: '#d9ffff', Ne: '#b3e3f5', Ar: '#80d1e3', Li: '#cc80ff', B: '#ffb5b5',
  Ag: '#c0c0c0', Au: '#ffd123', Ba: '#00c900', Mn: '#9c7ac7', Pb: '#575961', Hg: '#b8b8d0',
}
export const atomColor = (el: string) => CPK[el] ?? '#ff1493'

// Covalent radii (Å, Cordero 2008) for ball/stick sizing; van der Waals radii (Å, Bondi/Alvarez) for space-filling.
const COV: Record<string, number> = { H: 0.31, C: 0.76, N: 0.71, O: 0.66, F: 0.57, Cl: 1.02, S: 1.05, P: 1.07, Na: 1.66, K: 2.03, Br: 1.2, I: 1.39 }
const VDW: Record<string, number> = { H: 1.2, C: 1.7, N: 1.55, O: 1.52, F: 1.47, Cl: 1.75, S: 1.8, P: 1.8, Na: 2.27, K: 2.75, Br: 1.85, I: 1.98 }
export const covalentRadius = (el: string) => COV[el] ?? 1.0
export const vdwRadius = (el: string) => VDW[el] ?? 1.8

export const CATEGORY_COLORS: Record<string, string> = {
  alkali_metal: 'bg-rose-500/25 border-rose-400/60 text-rose-100',
  alkaline_earth_metal: 'bg-orange-500/25 border-orange-400/60 text-orange-100',
  transition_metal: 'bg-amber-500/20 border-amber-400/50 text-amber-100',
  post_transition_metal: 'bg-teal-500/20 border-teal-400/50 text-teal-100',
  metalloid: 'bg-lime-500/20 border-lime-400/50 text-lime-100',
  nonmetal: 'bg-sky-500/25 border-sky-400/60 text-sky-100',
  halogen: 'bg-cyan-500/25 border-cyan-300/60 text-cyan-100',
  noble_gas: 'bg-violet-500/25 border-violet-400/60 text-violet-100',
  lanthanide: 'bg-pink-500/20 border-pink-400/50 text-pink-100',
  actinide: 'bg-fuchsia-500/20 border-fuchsia-400/50 text-fuchsia-100',
}
// Pattern letters make categories distinguishable without color (accessibility).
export const CATEGORY_MARK: Record<string, string> = {
  alkali_metal: 'AM', alkaline_earth_metal: 'AE', transition_metal: 'TM', post_transition_metal: 'PT', metalloid: 'MD',
  nonmetal: 'NM', halogen: 'HA', noble_gas: 'NG', lanthanide: 'LA', actinide: 'AC',
}

/** Split a formula into text and subscript runs, e.g. "Al2(SO4)3" → Al₂(SO₄)₃. Leading coefficient stays normal size. */
export function formulaParts(f: string): { t: string; sub: boolean }[] {
  const parts: { t: string; sub: boolean }[] = []
  const lead = f.match(/^\d+/)
  let i = 0
  if (lead) { parts.push({ t: lead[0], sub: false }); i = lead[0].length }
  for (; i < f.length; i++) {
    const c = f[i]
    const isDigit = c >= '0' && c <= '9'
    const prev = f[i - 1]
    const sub = isDigit && i > 0 && prev !== ' ' && prev !== '+' && prev !== '·' && prev !== '>'
    const last = parts[parts.length - 1]
    if (last && last.sub === sub) last.t += c
    else parts.push({ t: c, sub })
  }
  return parts
}

export function splitEquation(eq: string): string[] {
  return eq.split(/(\s*->\s*|\s*\+\s*)/)
}

export function sci(n: number | null | undefined, digits = 4): string {
  if (n === null || n === undefined || Number.isNaN(n)) return '–'
  if (n === 0) return '0'
  const a = Math.abs(n)
  if (a >= 1e-3 && a < 1e6) return Number(n.toPrecision(digits)).toString()
  const [m, e] = n.toExponential(digits - 1).split('e')
  return `${m} × 10${toSup(String(Number(e)))}`
}

const SUP: Record<string, string> = { '-': '⁻', '0': '⁰', '1': '¹', '2': '²', '3': '³', '4': '⁴', '5': '⁵', '6': '⁶', '7': '⁷', '8': '⁸', '9': '⁹' }
export const toSup = (s: string) => s.split('').map((c) => SUP[c] ?? c).join('')

/** Parse a formula into element counts for display (e.g. animation layout). Mirrors the backend grammar loosely. */
export function countAtoms(f: string): Record<string, number> {
  const parse = (s: string, i: { v: number }, close?: string): Record<string, number> => {
    const out: Record<string, number> = {}
    const add = (el: string, n: number) => { out[el] = (out[el] ?? 0) + n }
    const num = () => { let d = ''; while (/\d/.test(s[i.v] ?? '')) d += s[i.v++]; return d ? Number(d) : 1 }
    while (i.v < s.length) {
      const c = s[i.v]
      if (c === close) { i.v++; break }
      if (c === '(' || c === '[') {
        i.v++
        const inner = parse(s, i, c === '(' ? ')' : ']')
        const k = num()
        for (const [el, n] of Object.entries(inner)) add(el, n * k)
      } else if (/[A-Z]/.test(c)) {
        let el = c; i.v++
        if (/[a-z]/.test(s[i.v] ?? '')) el += s[i.v++]
        add(el, num())
      } else i.v++
    }
    return out
  }
  return parse(f, { v: 0 })
}

export const SIMULATION_ROUTES: Record<string, string> = {
  periodic_table: '/periodic-table', atom_viewer: '/atom', molecule_viewer: '/molecules', mole_simulation: '/mole',
  mole_calculator: '/mole', reaction_explorer: '/reactions',
}
