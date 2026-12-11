import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router-dom'
import { api, blobUrl, del, downloadFile, patch, post, put } from '../../services/api'
import { Badge, ErrorBox, Field, Note, Spinner } from '../../components/ui'
import SlidePreview from './SlidePreview'
import type { PresentationFull, SlideContent, SlideRow, ThemeOption } from './types'

const STAGES = ['planning', 'retrieval', 'content', 'validation', 'assets', 'rendering', 'quality_assurance', 'previews', 'done']

/** Real preview image of the rendered .pptx (LibreOffice), with the HTML preview as fallback. */
function RealPreview({ pid, version, n, fallback }: { pid: string; version: number; n: number; fallback: React.ReactNode }) {
  const [url, setUrl] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let alive = true, u: string | null = null
    setUrl(null); setFailed(false)
    blobUrl(`/teacher/presentations/${pid}/previews/${n}?version=${version}`)
      .then((x) => { u = x; if (alive) setUrl(x); else URL.revokeObjectURL(x) })
      .catch(() => alive && setFailed(true))
    return () => { alive = false; if (u) URL.revokeObjectURL(u) }
  }, [pid, version, n])
  if (failed) return <>{fallback}</>
  return url ? <img src={url} alt="" className="aspect-video w-full rounded-sm" /> : <div className="aspect-video w-full animate-pulse bg-navy-800" />
}

function JobProgress({ p }: { p: PresentationFull }) {
  const { t } = useTranslation()
  const j = p.job
  if (!j || j.status === 'completed') return null
  if (j.status === 'failed') return <Note tone="red">{t('pres.jobFailed')}: {j.error_message}</Note>
  const idx = Math.max(STAGES.indexOf(j.stage), 0)
  return (
    <div className="card space-y-2" role="status" aria-live="polite">
      <div className="flex items-center justify-between text-sm"><span>{t(`pres.job.${j.job_type}`)} · {t(`pres.stage.${j.stage || 'planning'}`)}</span><span className="tabular-nums text-cyan-300">{j.progress}%</span></div>
      <div className="h-2 overflow-hidden rounded-full bg-navy-800"><div className="h-full bg-cyan-400 transition-all" style={{ width: `${j.progress}%` }} /></div>
      <ol className="flex flex-wrap gap-1.5 text-[11px]">{STAGES.slice(0, -1).map((s, i) => (
        <li key={s} className={`rounded px-1.5 py-0.5 ${i < idx ? 'bg-emerald-500/15 text-emerald-300' : i === idx ? 'bg-cyan-500/20 text-cyan-200' : 'bg-navy-800 text-slate-500'}`}>{t(`pres.stage.${s}`)}</li>))}</ol>
    </div>)
}

function SlideForm({ row, onSave, onCancel }: { row: SlideRow; onSave: (c: Partial<SlideContent>) => Promise<void>; onCancel: () => void }) {
  const { t } = useTranslation()
  const c = row.content
  const [title, setTitle] = useState(c.title)
  const [subtitle, setSubtitle] = useState(c.subtitle ?? '')
  const [body, setBody] = useState(c.body ?? '')
  const [bullets, setBullets] = useState(c.bullet_points.join('\n'))
  const [formula, setFormula] = useState(c.formula ?? '')
  const [notes, setNotes] = useState(c.speaker_notes)
  const [busy, setBusy] = useState(false)
  const has = (k: 'subtitle' | 'body' | 'bullets' | 'formula') => ({
    subtitle: c.type === 'title', body: !['title', 'quiz', 'comparison', 'example', 'references', 'exercise', 'learning_objectives'].includes(c.type) || !!c.body,
    bullets: ['learning_objectives', 'concept', 'formula', 'molecular_structure', 'reaction', 'diagram', 'exercise', 'summary'].includes(c.type),
    formula: ['formula', 'concept', 'molecular_structure'].includes(c.type),
  }[k])
  const save = async () => {
    setBusy(true)
    const changes: Partial<SlideContent> = { title, speaker_notes: notes }
    if (has('subtitle')) changes.subtitle = subtitle || null
    if (has('body')) changes.body = body || null
    if (has('bullets')) changes.bullet_points = bullets.split('\n').map((x) => x.trim()).filter(Boolean)
    if (has('formula')) changes.formula = formula || null
    try { await onSave(changes) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-2.5">
      <Field label={t('pres.slideTitle')}><input className="input" value={title} maxLength={70} onChange={(e) => setTitle(e.target.value)} /></Field>
      {has('subtitle') && <Field label={t('pres.subtitleField')}><input className="input" value={subtitle} maxLength={140} onChange={(e) => setSubtitle(e.target.value)} /></Field>}
      {has('body') && <Field label={t('pres.body')} hint={`${body.length}/420`}><textarea className="input min-h-20" value={body} maxLength={420} onChange={(e) => setBody(e.target.value)} /></Field>}
      {has('bullets') && <Field label={t('pres.bullets')} hint={t('pres.bulletsHint')}><textarea className="input min-h-24 font-mono text-xs" value={bullets} onChange={(e) => setBullets(e.target.value)} /></Field>}
      {has('formula') && <Field label={t('pres.formula')}><input className="input font-mono" value={formula} maxLength={80} onChange={(e) => setFormula(e.target.value)} /></Field>}
      {['quiz', 'example', 'reaction', 'comparison', 'molecular_structure'].includes(c.type) && <p className="text-xs text-slate-400">{t('pres.verifiedPartsNote')}</p>}
      <Field label={t('pres.notes')}><textarea className="input min-h-28 text-xs" value={notes} maxLength={3000} onChange={(e) => setNotes(e.target.value)} /></Field>
      <div className="flex gap-2"><button className="btn-primary" onClick={save} disabled={busy}>{busy ? t('common.generating') : t('pres.saveSlide')}</button>
        <button className="btn-ghost" onClick={onCancel}>{t('common.cancel')}</button></div>
    </div>)
}

export default function PresentationEditor() {
  const { id } = useParams()
  const { t } = useTranslation()
  const [p, setP] = useState<PresentationFull | null>(null)
  const [themes, setThemes] = useState<ThemeOption[]>([])
  const [sel, setSel] = useState(0)
  const [editing, setEditing] = useState(false)
  const [err, setErr] = useState<unknown>(null)
  const [preview, setPreview] = useState<'real' | 'html'>('real')
  const timer = useRef<number | undefined>(undefined)

  const load = async () => {
    try {
      const d = await api<PresentationFull>(`/teacher/presentations/${id}`)
      setP(d)
      if (d.job && (d.job.status === 'queued' || d.job.status === 'running')) timer.current = window.setTimeout(load, 900)
    } catch (e) { setErr(e) }
  }
  useEffect(() => {
    load()
    api<{ themes: ThemeOption[] }>('/teacher/presentations/options').then((o) => setThemes(o.themes)).catch(() => {})
    return () => window.clearTimeout(timer.current)
  }, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  const act = async (fn: () => Promise<unknown>) => {
    setErr(null)
    try { await fn(); window.clearTimeout(timer.current); await load() } catch (e) { setErr(e) }
  }
  if (!p) return err ? <ErrorBox error={err} /> : <Spinner />
  const busy = !!p.job && (p.job.status === 'queued' || p.job.status === 'running')
  const theme = themes.find((x) => x.id === p.theme)
  const slides = p.slides
  const cur = slides[Math.min(sel, slides.length - 1)]
  const base = `/teacher/presentations/${p.id}`
  const realOk = !!p.validation?.previews?.ok && preview === 'real' && !busy
  const show = (s: SlideRow, small = false) => {
    const html = <SlidePreview slide={{ ...s.content, slide_number: s.slide_number }} theme={theme} total={slides.length} deckTitle={p.title} small={small} />
    return realOk ? <RealPreview pid={p.id} version={p.current_version} n={s.slide_number} fallback={html} /> : html
  }
  const reorder = (i: number, d: number) => {
    const ids = slides.map((s) => s.id), j = i + d
    if (j < 0 || j >= ids.length) return
    ;[ids[i], ids[j]] = [ids[j], ids[i]]
    act(() => put(`${base}/slides/order`, { slide_ids: ids })).then(() => setSel(j))
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <Link to="/teacher/presentations" className="text-sm text-cyan-300 hover:underline">← {t('pres.title')}</Link>
        <h1 className="h1 mr-auto">{p.title}</h1>
        <Badge tone={p.status === 'completed' ? 'green' : p.status === 'failed' ? 'red' : 'orange'}>{t(`pres.status.${p.status}`)}</Badge>
        <select className="input w-48" value={p.theme} disabled={busy} aria-label={t('pres.theme')}
          onChange={(e) => act(() => patch(base, { theme: e.target.value }))}>
          {themes.map((th) => <option key={th.id} value={th.id}>{th.label}</option>)}</select>
        <button className="btn-ghost" disabled={busy} onClick={() => confirm(t('pres.confirmRegenerate')) && act(() => post(`${base}/regenerate`))}>↻ {t('pres.regenerateAll')}</button>
        <button className="btn-primary" disabled={busy || !p.download_ready} onClick={() => act(() => downloadFile(`${base}/download`, p.filename))}>⬇ {t('pres.download')} (.pptx)</button>
      </div>
      <JobProgress p={p} />
      <ErrorBox error={err} />

      {slides.length > 0 && cur && (
        <div className="grid gap-4 lg:grid-cols-[220px_minmax(0,1fr)_340px]">
          <nav aria-label={t('pres.slides')} className="max-h-[75vh] space-y-2 overflow-y-auto pr-1">
            {slides.map((s, i) => (
              <button key={s.id} onClick={() => { setSel(i); setEditing(false) }} aria-current={i === sel}
                className={`block w-full overflow-hidden rounded-md border text-left ${i === sel ? 'border-cyan-400 ring-2 ring-cyan-400/40' : 'border-navy-700 hover:border-navy-600'}`}>
                <div className="pointer-events-none">{show(s, true)}</div>
                <div className="flex items-center gap-1 bg-navy-850 px-1.5 py-1 text-[11px] text-slate-300"><span className="tabular-nums text-slate-500">{s.slide_number}</span><span className="truncate">{s.title}</span></div>
              </button>))}
          </nav>

          <div className="space-y-2">
            <div className="overflow-hidden rounded-lg border border-navy-700 shadow-xl">{show(cur)}</div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
              <span>{t(`pres.type.${cur.slide_type}`)}</span>
              <span className="ml-auto" role="group" aria-label={t('pres.previewMode')}>
                <button className={`rounded px-2 py-0.5 ${preview === 'real' ? 'bg-navy-700 text-white' : ''}`} onClick={() => setPreview('real')}>{t('pres.previewReal')}</button>
                <button className={`rounded px-2 py-0.5 ${preview === 'html' ? 'bg-navy-700 text-white' : ''}`} onClick={() => setPreview('html')}>{t('pres.previewQuick')}</button>
              </span>
            </div>
            {!p.validation?.previews?.ok && p.validation?.previews?.reason && <p className="text-xs text-slate-500">{t('pres.noRealPreview')}: {p.validation.previews.reason}</p>}
            <details className="card text-sm">
              <summary className="cursor-pointer text-slate-200">{t('pres.notes')}</summary>
              <pre className="mt-2 whitespace-pre-wrap font-sans text-xs text-slate-300">{cur.speaker_notes}</pre>
            </details>
          </div>

          <aside className="space-y-3">
            <div className="card space-y-2">
              <div className="flex flex-wrap gap-1.5">
                <button className="btn-ghost px-2 py-1 text-xs" disabled={busy} onClick={() => setEditing(!editing)}>✎ {t('common.edit')}</button>
                <button className="btn-ghost px-2 py-1 text-xs" disabled={busy || !cur.regenerable} onClick={() => act(() => post(`${base}/regenerate-slide`, { slide_id: cur.id }))}>↻ {t('pres.regenerateSlide')}</button>
                <button className="btn-ghost px-2 py-1 text-xs" disabled={busy || sel === 0} onClick={() => reorder(sel, -1)} aria-label={t('pres.moveUp')}>↑</button>
                <button className="btn-ghost px-2 py-1 text-xs" disabled={busy || sel === slides.length - 1} onClick={() => reorder(sel, 1)} aria-label={t('pres.moveDown')}>↓</button>
                <button className="btn-ghost px-2 py-1 text-xs" disabled={busy} onClick={() => act(() => post(`${base}/slides`, { position: cur.slide_number + 1, slide: { slide_number: 1, type: 'summary', title: t('pres.newSlide'), bullet_points: [t('pres.newPoint')] } })).then(() => setSel(sel + 1))}>+ {t('pres.addSlide')}</button>
                <button className="btn-danger px-2 py-1 text-xs" disabled={busy || slides.length <= 1} onClick={() => confirm(t('pres.confirmDeleteSlide')) && act(() => del(`${base}/slides/${cur.id}`)).then(() => setSel(Math.max(0, sel - 1)))}>✕ {t('common.delete')}</button>
              </div>
              {editing && <SlideForm key={cur.id + p.current_version} row={cur} onCancel={() => setEditing(false)}
                onSave={(c) => act(() => patch(`${base}/slides/${cur.id}`, c)).then(() => setEditing(false))} />}
            </div>

            <div className="card space-y-1.5 text-sm">
              <div className="h2 text-base">{t('pres.quality')}</div>
              {p.validation?.ok ? <Badge tone="green">✓ {t('pres.qaPassed')}</Badge> : p.current_version ? <Badge tone="red">{t('pres.qaFailed')}</Badge> : null}
              {p.validation?.stats && <ul className="text-xs text-slate-400">
                <li>{t('pres.slides')}: {p.validation.stats.slides} · {t('pres.notesCount')}: {p.validation.stats.slides_with_notes}</li>
                <li>{t('pres.editableShapes')}: {p.validation.stats.editable_text_shapes} · {t('pres.images')}: {p.validation.stats.pictures}</li>
                <li>{t('pres.minFont')}: {p.validation.stats.min_font_pt} pt · {Math.round((p.validation.stats.file_size ?? 0) / 1024)} KB</li>
                {p.validation.previews?.renderer && <li>{t('pres.openedIn')}: {p.validation.previews.renderer}</li>}
              </ul>}
              {(p.validation?.errors ?? []).map((e, i) => <p key={i} className="text-xs text-red-300">{e}</p>)}
              <p className="text-xs text-slate-500">{t('pres.model')}: {p.model_version}</p>
            </div>

            <div className="card text-sm">
              <div className="h2 mb-1.5 text-base">{t('pres.versions')}</div>
              <ul className="max-h-48 space-y-1 overflow-y-auto text-xs">
                {p.versions.map((v) => (
                  <li key={v.version_number} className="flex items-center gap-2">
                    <span className="w-8 tabular-nums text-slate-400">v{v.version_number}</span>
                    <span className="truncate text-slate-300">{t(`pres.note.${v.note}`, { defaultValue: v.note })}</span>
                    <span className="ml-auto text-slate-500">{new Date(v.created_at).toLocaleTimeString()}</span>
                    <button className="text-cyan-300 hover:underline" disabled={!v.valid}
                      onClick={() => act(() => downloadFile(`${base}/download?version=${v.version_number}`, p.filename))} aria-label={`${t('pres.download')} v${v.version_number}`}>⬇</button>
                  </li>))}
              </ul>
            </div>
          </aside>
        </div>)}
    </div>)
}
