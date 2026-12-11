import type { CSSProperties, ReactNode } from 'react'
import { Formula } from '../../components/ui'
import type { SlideContent, ThemeOption } from './types'

/** Lightweight HTML approximation of a slide (16:9), used for instant feedback while
 *  editing and when LibreOffice previews of the real .pptx are not available. */
const FALLBACK: ThemeOption = { id: 'modern_science', label: '', background: 'FFFFFF', accent: '0284C7', title: '0B2545', text: '1F2937', surface: 'F1F7FB' }

function Rich({ text }: { text: string }) {
  // formulas inside text get real subscripts; numbers with ^ get superscripts
  const parts = text.split(/(\b\d*(?:[A-Z][a-z]?\d*|\((?:[A-Z][a-z]?\d*)+\)\d*)+\b|10\^-?\d+)/g)
  return <>{parts.map((p, i) => {
    if (/^10\^/.test(p)) return <span key={i}>10<sup>{p.slice(3)}</sup></span>
    if (/[A-Za-z)]\d/.test(p) && /^[\dA-Z(]/.test(p)) return <Formula key={i} f={p} />
    return <span key={i}>{p}</span>
  })}</>
}

export default function SlidePreview({ slide, theme, total, deckTitle, small = false }: {
  slide: SlideContent; theme?: ThemeOption; total: number; deckTitle: string; small?: boolean
}) {
  const t = theme ?? FALLBACK
  const c = (h: string) => `#${h}`
  const base: CSSProperties = { background: c(t.background), color: c(t.text), containerType: 'inline-size' }
  const fs = (v: number) => `${v / 13.33}cqw` // pt-ish scaled to slide width
  const box: CSSProperties = { background: c(t.surface), borderRadius: '1cqw', border: `0.15cqw solid ${c(t.accent)}33` }
  let body: ReactNode = null
  const bullets = (items: string[], size = 2.1) => (
    <ul style={{ fontSize: fs(size * 10), lineHeight: 1.35 }} className="space-y-[0.6cqw]">
      {items.map((b, i) => <li key={i} className="flex gap-[1cqw]"><span style={{ color: c(t.accent) }}>•</span><span><Rich text={b} /></span></li>)}
    </ul>)
  const s = slide
  switch (s.type) {
    case 'title':
      return (
        <div style={base} className="relative aspect-video w-full overflow-hidden">
          <div className="absolute inset-y-0 left-0 w-[2.4%]" style={{ background: c(t.accent) }} />
          <div className="absolute left-[7.5%] top-[30%] w-[58%]">
            <div style={{ fontSize: fs(42), color: c(t.title), fontWeight: 700, lineHeight: 1.15 }}><Rich text={s.title} /></div>
            {s.subtitle && <div style={{ fontSize: fs(20), color: c(t.accent), marginTop: '1.5cqw' }}>{s.subtitle}</div>}
          </div>
          <svg viewBox="0 0 100 100" className="absolute right-[8%] top-[22%] w-[22%]" aria-hidden>
            {[0, 1, 2, 3, 4, 5].map((k) => {
              const a = Math.PI / 6 + (k * Math.PI) / 3, b = Math.PI / 6 + ((k + 1) * Math.PI) / 3
              return <line key={k} x1={50 + 40 * Math.cos(a)} y1={50 + 40 * Math.sin(a)} x2={50 + 40 * Math.cos(b)} y2={50 + 40 * Math.sin(b)} stroke={c(t.accent)} strokeOpacity=".3" strokeWidth="2.5" />
            })}
            {[0, 1, 2, 3, 4, 5].map((k) => { const a = Math.PI / 6 + (k * Math.PI) / 3; return <circle key={k} cx={50 + 40 * Math.cos(a)} cy={50 + 40 * Math.sin(a)} r={k % 2 ? 7 : 5.5} fill={c(t.accent)} /> })}
          </svg>
        </div>)
    case 'learning_objectives':
      body = <div className="space-y-[1.2cqw]">{(s.bullet_points.length ? s.bullet_points : [s.body ?? '']).map((o, i) => (
        <div key={i} style={{ ...box, fontSize: fs(18) }} className="flex items-center gap-[1.5cqw] px-[1.5cqw] py-[1.1cqw]">
          <span style={{ background: c(t.accent), color: '#fff', width: '3.4cqw', height: '3.4cqw', fontSize: fs(15) }} className="grid shrink-0 place-items-center rounded-full font-bold">{i + 1}</span>
          <Rich text={o} /></div>))}</div>
      break
    case 'formula':
      body = <><div style={{ ...box, fontSize: fs(36), color: c(t.title) }} className="mx-auto mb-[2cqw] w-3/4 py-[2cqw] text-center font-bold"><Rich text={s.formula ?? ''} /></div>{bullets(s.bullet_points, 1.9)}</>
      break
    case 'reaction':
      body = <>
        <div className="mb-[1.5cqw] flex items-center justify-center gap-[1.2cqw]" style={{ fontSize: fs(24), color: c(t.title) }}>
          {(s.equation ?? '').split('->').map((side, si) => (
            <div key={si} className="flex items-center gap-[1.2cqw]">
              {si === 1 && <span style={{ color: c(t.accent), fontSize: fs(34) }}>➜</span>}
              {side.split('+').map((sp, k) => <span key={k} className="flex items-center gap-[1.2cqw]">{k > 0 && <span style={{ opacity: .6 }}>+</span>}
                <span style={box} className="px-[2cqw] py-[1.4cqw] font-bold"><Formula f={sp.trim()} /></span></span>)}
            </div>))}
        </div>
        {bullets(s.bullet_points, 1.8)}
        {s.body && <p style={{ fontSize: fs(17), marginTop: '1cqw' }}><Rich text={s.body} /></p>}
      </>
      break
    case 'comparison':
      body = s.comparison && <table className="w-full" style={{ fontSize: fs(16), borderCollapse: 'collapse' }}>
        <thead><tr>{s.comparison.headers.map((h, i) => <th key={i} style={{ background: c(t.accent), color: '#fff', padding: '0.8cqw', textAlign: 'left' }}>{h}</th>)}</tr></thead>
        <tbody>{s.comparison.rows.map((r, i) => <tr key={i} style={{ background: i % 2 ? c(t.background) : c(t.surface) }}>{r.map((x, k) => <td key={k} style={{ padding: '0.8cqw', fontWeight: k ? 400 : 700 }}><Rich text={x} /></td>)}</tr>)}</tbody>
      </table>
      break
    case 'example':
      body = s.example && <>
        <div style={{ ...box, fontSize: fs(18) }} className="mb-[1.5cqw] px-[1.5cqw] py-[1cqw]"><Rich text={s.example.problem} /></div>
        <ol style={{ fontSize: fs(17) }} className="mb-[1.5cqw] space-y-[0.5cqw]">{s.example.steps.map((st, i) => <li key={i}>{i + 1}. <Rich text={st} /></li>)}</ol>
        <div style={{ background: c(t.accent), color: '#fff', fontSize: fs(20), borderRadius: '1cqw' }} className="inline-block px-[3cqw] py-[1cqw] font-bold"><Rich text={s.example.answer} /></div>
        {s.example.engine_verified && <span style={{ fontSize: fs(11), color: '#047857', marginLeft: '1.5cqw' }}>✓ Chemistry Engine</span>}
      </>
      break
    case 'quiz':
      body = <div className="space-y-[1.5cqw]">{s.quiz.map((q, qi) => (
        <div key={qi}><div style={{ fontSize: fs(19), color: c(t.title), fontWeight: 700, marginBottom: '1cqw' }}><Rich text={q.question} /></div>
          <div className="grid grid-cols-2 gap-[1cqw]">{q.options.map((o, i) => <div key={i} style={{ ...box, fontSize: fs(15) }} className="px-[1.4cqw] py-[1cqw]">{'ABCD'[i]}. <Rich text={o} /></div>)}</div></div>))}</div>
      break
    case 'references':
      body = <ol style={{ fontSize: fs(15) }} className="space-y-[0.8cqw]">{s.references.map((r, i) => <li key={i}>[{i + 1}] {r.title}{r.license ? ` — ${r.license}` : ''}<div style={{ opacity: .7 }}>{r.url}</div></li>)}</ol>
      break
    case 'exercise':
      body = <ol style={{ fontSize: fs(20) }} className="space-y-[1.2cqw]">{s.bullet_points.map((b, i) => <li key={i}>{i + 1}. <Rich text={b} /></li>)}</ol>
      break
    default: {
      const vis = s.visual?.type && s.visual.type !== 'none'
      body = <div className={vis ? 'grid grid-cols-[1.4fr_1fr] gap-[3cqw]' : ''}>
        <div>
          {s.type === 'molecular_structure' && s.formula && <div style={{ fontSize: fs(32), color: c(t.accent), fontWeight: 700 }}><Formula f={s.formula} /></div>}
          {s.body && <p style={{ fontSize: fs(19), lineHeight: 1.35, marginBottom: '1.5cqw' }}><Rich text={s.body} /></p>}
          {bullets(s.bullet_points, 1.9)}
          {s.type !== 'molecular_structure' && s.formula && <div style={{ ...box, fontSize: fs(22), color: c(t.title) }} className="mt-[2cqw] py-[1cqw] text-center font-bold"><Rich text={s.formula} /></div>}
        </div>
        {vis && <div style={{ ...box, background: s.visual.type === 'molecule_2d' ? '#fff' : c(t.surface), color: '#475569', fontSize: fs(14) }} className="grid aspect-square place-items-center text-center">
          {s.visual.type === 'atom_diagram' ? '⚛ ' : '⌬ '}{s.visual.asset_id}</div>}
      </div>
    }
  }
  return (
    <div style={base} className="relative aspect-video w-full overflow-hidden" aria-label={`Slide ${s.slide_number}: ${s.title}`}>
      <div className="absolute left-[3.2%] top-[7.2%] h-[9%] w-[0.7%]" style={{ background: c(t.accent) }} />
      <div className="absolute left-[5.3%] right-[5.3%] top-[5.6%]" style={{ fontSize: fs(30), fontWeight: 700, color: c(t.title) }}><Rich text={s.title} /></div>
      <div className={`absolute left-[5.3%] right-[5.3%] top-[21.6%] bottom-[10%] overflow-hidden ${small ? '' : ''}`}>{body}</div>
      <div className="absolute bottom-[3.5%] left-[5.3%] right-[5.3%] flex justify-between border-t pt-[0.6cqw]" style={{ borderColor: `${c(t.text)}22`, fontSize: fs(10), opacity: .6 }}>
        <span>{deckTitle}</span><span>{s.slide_number} / {total}</span></div>
    </div>)
}
