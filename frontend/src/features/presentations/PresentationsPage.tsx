import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { api, del, post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Language, Level } from '../../types'
import { Badge, ErrorBox, Field, PageHeader, Spinner, useApi } from '../../components/ui'
import type { Outline, OutlineItem, PresentationSummary, SlideType, ThemeId, ThemeOption } from './types'

interface Options { topics: { id: string; title: string }[]; themes: ThemeOption[]; slide_types: SlideType[] }

const ADDABLE: SlideType[] = ['concept', 'summary', 'exercise', 'quiz']

function ThemeCard({ th, active, onPick }: { th: ThemeOption; active: boolean; onPick: () => void }) {
  return (
    <button type="button" onClick={onPick} aria-pressed={active}
      className={`overflow-hidden rounded-lg border text-left transition ${active ? 'border-cyan-400 ring-2 ring-cyan-400/40' : 'border-navy-600 hover:border-cyan-500/60'}`}>
      <div className="relative aspect-video" style={{ background: `#${th.background}` }}>
        <div className="absolute left-[8%] top-[18%] h-[14%] w-[2.5%]" style={{ background: `#${th.accent}` }} />
        <div className="absolute left-[14%] top-[18%] h-[14%] w-[55%] rounded-sm" style={{ background: `#${th.title}`, opacity: .85 }} />
        <div className="absolute left-[14%] top-[45%] h-[7%] w-[65%] rounded-sm" style={{ background: `#${th.text}`, opacity: .35 }} />
        <div className="absolute left-[14%] top-[60%] h-[7%] w-[50%] rounded-sm" style={{ background: `#${th.text}`, opacity: .35 }} />
        <div className="absolute right-[10%] top-[40%] h-[30%] w-[18%] rounded-full border-2" style={{ borderColor: `#${th.accent}` }} />
      </div>
      <div className="bg-navy-850 px-2 py-1.5 text-xs text-slate-200">{th.label}</div>
    </button>)
}

function OutlineEditor({ outline, onChange, types }: { outline: Outline; onChange: (o: Outline) => void; types: SlideType[] }) {
  const { t } = useTranslation()
  const items = outline.items
  const set = (next: OutlineItem[]) => onChange({ ...outline, items: next })
  const move = (i: number, d: number) => {
    const j = i + d
    if (j < 0 || j >= items.length) return
    const n = [...items]; [n[i], n[j]] = [n[j], n[i]]; set(n)
  }
  const [addType, setAddType] = useState<SlideType>('concept')
  return (
    <div className="space-y-2">
      <Field label={t('pres.deckTitle')}><input className="input" value={outline.title} maxLength={70} onChange={(e) => onChange({ ...outline, title: e.target.value })} /></Field>
      <div className="label">{t('pres.objectives')}</div>
      {outline.objectives.map((o, i) => (
        <input key={i} className="input" value={o} maxLength={118} aria-label={`${t('pres.objectives')} ${i + 1}`}
          onChange={(e) => onChange({ ...outline, objectives: outline.objectives.map((x, k) => (k === i ? e.target.value : x)) })} />))}
      <div className="label mt-3">{t('pres.outline')} · {items.length} {t('pres.slides')}</div>
      <ol className="space-y-1.5">
        {items.map((it, i) => (
          <li key={i} className="flex items-center gap-2 rounded-lg border border-navy-700 bg-navy-850 px-2 py-1.5">
            <span className="w-6 text-right text-xs tabular-nums text-slate-500">{i + 1}</span>
            <Badge tone={it.type === 'quiz' ? 'violet' : it.type === 'reaction' || it.type === 'example' ? 'green' : 'slate'}>{t(`pres.type.${it.type}`)}</Badge>
            <input className="input py-1" value={it.title} maxLength={70} aria-label={`${t('pres.slideTitle')} ${i + 1}`}
              onChange={(e) => set(items.map((x, k) => (k === i ? { ...x, title: e.target.value } : x)))} />
            <button className="btn-ghost px-2 py-1" onClick={() => move(i, -1)} disabled={i === 0} aria-label={t('pres.moveUp')}>↑</button>
            <button className="btn-ghost px-2 py-1" onClick={() => move(i, 1)} disabled={i === items.length - 1} aria-label={t('pres.moveDown')}>↓</button>
            <button className="btn-danger px-2 py-1" onClick={() => set(items.filter((_, k) => k !== i))} disabled={items.length <= 3} aria-label={t('common.remove')}>✕</button>
          </li>))}
      </ol>
      <div className="flex gap-2">
        <select className="input w-48" value={addType} onChange={(e) => setAddType(e.target.value as SlideType)} aria-label={t('pres.addSlide')}>
          {types.filter((x) => ADDABLE.includes(x)).map((x) => <option key={x} value={x}>{t(`pres.type.${x}`)}</option>)}
        </select>
        <button className="btn-ghost" onClick={() => set([...items.slice(0, -2), { type: addType, title: t(`pres.type.${addType}`), focus: addType === 'quiz' ? `quiz:${items.filter((x) => x.type === 'quiz').length}:1` : addType === 'concept' ? 'concept:scientific' : addType }, ...items.slice(-2)])}>
          + {t('pres.addSlide')}</button>
      </div>
    </div>)
}

export default function PresentationsPage() {
  const { t } = useTranslation()
  const s = useSession()
  const nav = useNavigate()
  const opts = useApi<Options>(() => api(`/teacher/presentations/options?language=${s.language}`), [s.language])
  const list = useApi<PresentationSummary[]>(() => api('/teacher/presentations'))
  const [cfg, setCfg] = useState({
    topic: 'chemical_bonding', education_level: s.level as Level, grade: '', language: s.language as Language,
    duration_minutes: 45, difficulty: 'mixed', teaching_style: 'lecture', slide_count: 12, quiz_questions: 3,
    theme: 'modern_science' as ThemeId, include_examples: true, include_molecular_diagrams: true, include_equations: true,
    include_practice: true, include_quiz: true, include_answer_key: true,
  })
  const [outline, setOutline] = useState<Outline | null>(null)
  const [busy, setBusy] = useState<'' | 'plan' | 'gen'>('')
  const [err, setErr] = useState<unknown>(null)
  const up = (k: string, v: unknown) => { setCfg({ ...cfg, [k]: v }); setOutline(null) }
  const body = () => ({ ...cfg, grade: cfg.grade || null })

  const plan = async () => {
    setBusy('plan'); setErr(null)
    try { setOutline(await post<Outline>('/teacher/presentations/outline', body())) } catch (e) { setErr(e) } finally { setBusy('') }
  }
  const generate = async () => {
    setBusy('gen'); setErr(null)
    try {
      const p = await post<PresentationSummary>('/teacher/presentations/generate', { ...body(), outline })
      nav(`/teacher/presentations/${p.id}`)
    } catch (e) { setErr(e); setBusy('') }
  }
  const toggles: [keyof typeof cfg, string][] = [['include_examples', 'incExamples'], ['include_molecular_diagrams', 'incMolecules'],
    ['include_equations', 'incEquations'], ['include_practice', 'incPractice'], ['include_quiz', 'incQuiz'], ['include_answer_key', 'incAnswerKey']]

  return (
    <div className="space-y-5">
      <PageHeader title={t('pres.title')} subtitle={t('pres.subtitle')} />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)]">
        <section className="card space-y-4" aria-labelledby="cfg">
          <h2 id="cfg" className="h2">1 · {t('pres.configure')}</h2>
          {opts.loading ? <Spinner /> : <ErrorBox error={opts.error} />}
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t('teacher.topic')}>
              <select className="input" value={cfg.topic} onChange={(e) => up('topic', e.target.value)}>
                {opts.data?.topics.map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}</select></Field>
            <Field label={t('common.language')}>
              <select className="input" value={cfg.language} onChange={(e) => up('language', e.target.value)}>
                {(['ko', 'vi', 'en'] as Language[]).map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}</select></Field>
            <Field label={t('common.level')}>
              <select className="input" value={cfg.education_level} onChange={(e) => up('education_level', e.target.value)}>
                {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}</select></Field>
            <Field label={t('pres.grade')} hint={t('common.optional')}>
              <input className="input" value={cfg.grade} maxLength={40} placeholder="Grade 10 / 고1 / Lớp 10" onChange={(e) => up('grade', e.target.value)} /></Field>
            <Field label={`${t('teacher.duration')} (${t('common.minutes')})`}>
              <input type="number" className="input" min={10} max={180} value={cfg.duration_minutes} onChange={(e) => up('duration_minutes', +e.target.value)} /></Field>
            <Field label={t('teacher.difficulty')}>
              <select className="input" value={cfg.difficulty} onChange={(e) => up('difficulty', e.target.value)}>
                {['mixed', 'easy', 'medium', 'hard'].map((d) => <option key={d} value={d}>{t(`teacher.diff.${d}`)}</option>)}</select></Field>
            <Field label={t('pres.style')}>
              <select className="input" value={cfg.teaching_style} onChange={(e) => up('teaching_style', e.target.value)}>
                {['lecture', 'inquiry', 'socratic'].map((d) => <option key={d} value={d}>{t(`pres.styles.${d}`)}</option>)}</select></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label={t('pres.slideCount')}><input type="number" className="input" min={5} max={30} value={cfg.slide_count} onChange={(e) => up('slide_count', +e.target.value)} /></Field>
              <Field label={t('pres.quizCount')}><input type="number" className="input" min={0} max={10} value={cfg.quiz_questions} onChange={(e) => up('quiz_questions', +e.target.value)} /></Field>
            </div>
          </div>
          <fieldset>
            <legend className="label">{t('pres.include')}</legend>
            <div className="grid gap-1.5 sm:grid-cols-2">
              {toggles.map(([k, label]) => (
                <label key={k} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={cfg[k] as boolean} onChange={(e) => up(k, e.target.checked)} className="accent-cyan-400" />{t(`pres.${label}`)}</label>))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="label">{t('pres.theme')}</legend>
            <div className="grid grid-cols-3 gap-2">
              {opts.data?.themes.map((th) => <ThemeCard key={th.id} th={th} active={cfg.theme === th.id} onPick={() => up('theme', th.id)} />)}
            </div>
          </fieldset>
          <button className="btn-primary w-full" onClick={plan} disabled={!!busy}>{busy === 'plan' ? t('common.generating') : t('pres.planOutline')}</button>
        </section>

        <section className="card space-y-3" aria-labelledby="ol">
          <h2 id="ol" className="h2">2 · {t('pres.reviewOutline')}</h2>
          {!outline ? <p className="muted">{t('pres.outlineHint')}</p> : (
            <>
              <OutlineEditor outline={outline} onChange={setOutline} types={opts.data?.slide_types ?? []} />
              <ErrorBox error={err} />
              <button className="btn-ai w-full" onClick={generate} disabled={!!busy || outline.items.length < 3}>
                {busy === 'gen' ? t('common.generating') : `✦ ${t('pres.generate')}`}</button>
              <p className="text-xs text-slate-500">{t('pres.privacyNote')}</p>
            </>)}
          {!outline && <ErrorBox error={err} />}
        </section>
      </div>

      <section className="card" aria-labelledby="mine">
        <h2 id="mine" className="h2 mb-3">{t('pres.mine')}</h2>
        {list.loading ? <Spinner /> : !list.data?.length ? <p className="muted">{t('common.none')}</p> : (
          <ul className="divide-y divide-navy-700">
            {list.data.map((p) => (
              <li key={p.id} className="flex flex-wrap items-center gap-3 py-2.5">
                <Link to={`/teacher/presentations/${p.id}`} className="font-medium text-white hover:text-cyan-300">{p.title}</Link>
                <Badge>{t(`langs.${p.language}`)}</Badge>
                <span className="text-xs text-slate-400">{p.slide_count} {t('pres.slides')} · v{p.current_version || '–'}</span>
                <Badge tone={p.status === 'completed' ? 'green' : p.status === 'failed' ? 'red' : 'orange'}>{t(`pres.status.${p.status}`)}</Badge>
                <span className="ml-auto text-xs text-slate-500">{new Date(p.created_at).toLocaleString()}</span>
                <button className="text-xs text-red-300 hover:underline" onClick={async () => { if (confirm(t('pres.confirmDelete'))) { await del(`/teacher/presentations/${p.id}`); list.reload() } }}>{t('common.delete')}</button>
              </li>))}
          </ul>)}
      </section>
    </div>)
}
