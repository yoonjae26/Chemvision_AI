import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, del, patch, post, upload } from '../../services/api'
import { Badge, ErrorBox, Field, PageHeader, Spinner, useApi } from '../../components/ui'

interface Doc { id: string; title: string; language: string; source_license: string; chunk_count: number; status: string; created_at: string }
interface Model { id: string; name: string; base_model: string; dataset_version: string | null; status: string; serving_url: string | null; created_at: string }
interface Metrics { [k: string]: number | null }
interface ConfigResult {
  status: string; reason?: string; overall?: Metrics; per_language?: Record<string, Metrics>
  targets?: Record<string, { target: number; value: number | null; met: boolean }>
}
interface EvalRun { id: string; status: string; model_label: string; benchmark_version: string; created_at: string; error_message?: string | null
  metrics?: { configs: Record<string, ConfigResult> } }

const TARGET_KEYS = ['knowledge_accuracy', 'calculation_accuracy', 'relevance', 'multilingual_consistency', 'groundedness', 'ood_handling']
const pct = (v: number | null | undefined) => (v == null ? '–' : `${(v * 100).toFixed(1)}%`)

function RagDocuments() {
  const { t } = useTranslation()
  const docs = useApi<{ documents: Doc[]; total_chunks: number }>(() => api('/admin/rag/documents'))
  const [form, setForm] = useState({ title: '', language: 'en', source_license: '', source_url: '' })
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const submit = async () => {
    if (!file) return
    const fd = new FormData()
    fd.append('file', file)
    Object.entries(form).forEach(([k, v]) => v && fd.append(k, v))
    setBusy(true); setError(null)
    try { await upload('/admin/rag/documents', fd); setFile(null); setForm({ ...form, title: '' }); docs.reload() } catch (e) { setError(e) } finally { setBusy(false) }
  }
  const uploaded = docs.data?.documents.filter((d) => !d.source_license.startsWith('ChemVision curated') && !d.title.includes('PubChem CID')) ?? []
  return (
    <section className="card space-y-3">
      <div className="flex items-center justify-between"><h2 className="h2">{t('aiadmin.rag')}</h2>
        {docs.data && <span className="text-xs text-slate-400">{docs.data.documents.length} {t('aiadmin.documents')} · {docs.data.total_chunks} chunks</span>}</div>
      <p className="muted text-sm">{t('aiadmin.ragHint')}</p>
      <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-5">
        <Field label={t('aiadmin.file')} id="rf"><input id="rf" className="input" type="file" accept=".pdf,.txt,.md" onChange={(e) => setFile(e.target.files?.[0] ?? null)} /></Field>
        <Field label={t('aiadmin.docTitle')} id="rt"><input id="rt" className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></Field>
        <Field label={t('common.language')} id="rl"><select id="rl" className="input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
          {['ko', 'vi', 'en'].map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}</select></Field>
        <Field label={t('aiadmin.license')} id="rli"><input id="rli" className="input" placeholder="CC BY 4.0" value={form.source_license} onChange={(e) => setForm({ ...form, source_license: e.target.value })} /></Field>
        <Field label="URL" id="ru"><input id="ru" className="input" value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} /></Field>
      </div>
      <button className="btn-primary" disabled={!file || !form.title || !form.source_license || busy} onClick={submit}>{busy ? t('common.generating') : t('aiadmin.upload')}</button>
      <ErrorBox error={error} />
      {uploaded.length > 0 && (
        <table className="w-full text-sm">
          <tbody>{uploaded.map((d) => (
            <tr key={d.id} className="border-t border-navy-800">
              <td className="py-1.5">{d.title}</td><td><Badge tone="slate">{d.language}</Badge></td><td className="text-slate-400">{d.source_license}</td>
              <td className="text-slate-400">{d.chunk_count} chunks</td>
              <td className="text-right"><button className="text-xs text-red-300 hover:underline" onClick={async () => { await del(`/admin/rag/documents/${d.id}`); docs.reload() }}>{t('common.remove')}</button></td>
            </tr>))}</tbody>
        </table>
      )}
    </section>
  )
}

function Models() {
  const { t } = useTranslation()
  const models = useApi<{ models: Model[]; serving: { base_url_configured: boolean; model: string; external_llm_allowed: boolean } }>(() => api('/admin/models'))
  const [error, setError] = useState<unknown>(null)
  const act = async (id: string, status: string) => { try { await patch(`/admin/models/${id}`, { status }); models.reload() } catch (e) { setError(e) } }
  const s = models.data?.serving
  return (
    <section className="card space-y-2">
      <h2 className="h2">{t('aiadmin.models')}</h2>
      {s && (
        <div className="flex flex-wrap gap-1.5 text-xs">
          <Badge tone={s.base_url_configured ? 'green' : 'orange'}>{s.base_url_configured ? t('aiadmin.endpointOn') : t('aiadmin.endpointOff')}</Badge>
          <Badge tone="violet">{s.model}</Badge>
          <Badge tone={s.external_llm_allowed ? 'orange' : 'green'}>{s.external_llm_allowed ? t('aiadmin.externalOn') : t('aiadmin.externalOff')}</Badge>
        </div>
      )}
      <p className="muted text-sm">{t('aiadmin.modelsHint')}</p>
      {models.data && models.data.models.length === 0 && <p className="text-sm text-slate-400">{t('aiadmin.noModels')}</p>}
      <table className="w-full text-sm"><tbody>{models.data?.models.map((m) => (
        <tr key={m.id} className="border-t border-navy-800">
          <td className="py-1.5 font-mono">{m.name}</td><td className="text-slate-400">{m.base_model}</td><td className="text-slate-400">{m.dataset_version}</td>
          <td><Badge tone={m.status === 'active' ? 'green' : 'slate'}>{m.status}</Badge></td>
          <td className="text-right">{m.status !== 'active' && <button className="text-xs text-cyan-300 hover:underline" onClick={() => act(m.id, 'active')}>{t('aiadmin.activate')}</button>}</td>
        </tr>))}</tbody></table>
      <ErrorBox error={error} />
    </section>
  )
}

function Evaluations() {
  const { t } = useTranslation()
  const runs = useApi<{ evaluations: EvalRun[] }>(() => api('/admin/evaluations'))
  const [detail, setDetail] = useState<EvalRun | null>(null)
  const [configs, setConfigs] = useState<string[]>(['engine_rag_offline', 'base', 'ft', 'ft_rag', 'ft_rag_engine'])
  const [error, setError] = useState<unknown>(null)
  const running = runs.data?.evaluations.some((e) => e.status === 'queued' || e.status === 'running')
  useEffect(() => {
    if (!running) return
    const id = setInterval(runs.reload, 3000)
    return () => clearInterval(id)
  }, [running]) // eslint-disable-line react-hooks/exhaustive-deps
  const latest = runs.data?.evaluations.find((e) => e.status === 'completed')
  useEffect(() => { if (latest) api<EvalRun>(`/admin/evaluations/${latest.id}`).then(setDetail).catch(setError) }, [latest?.id]) // eslint-disable-line react-hooks/exhaustive-deps
  const start = async () => { setError(null); try { await post('/admin/evaluations/run', { configs }); runs.reload() } catch (e) { setError(e) } }
  const all = ['engine_rag_offline', 'base', 'ft', 'ft_rag', 'ft_rag_engine']
  return (
    <section className="card space-y-3">
      <h2 className="h2">{t('aiadmin.evals')}</h2>
      <p className="muted text-sm">{t('aiadmin.evalsHint')}</p>
      <div className="flex flex-wrap items-center gap-2">
        {all.map((c) => (
          <label key={c} className="chip border-navy-600 text-xs">
            <input type="checkbox" className="mr-1" checked={configs.includes(c)} onChange={(e) => setConfigs(e.target.checked ? [...configs, c] : configs.filter((x) => x !== c))} />{t(`aiadmin.cfg.${c}`)}
          </label>))}
        <button className="btn-ai" disabled={!configs.length || running} onClick={start}>▶ {t('aiadmin.run')}</button>
        {running && <Spinner label={t('aiadmin.running')} />}
      </div>
      <ErrorBox error={error} />
      {detail?.metrics && (
        <div className="overflow-x-auto">
          <div className="mb-1 text-xs text-slate-400">{detail.benchmark_version} · {new Date(detail.created_at).toLocaleString()}</div>
          <table className="w-full text-sm">
            <thead><tr className="text-left text-slate-400"><th>{t('aiadmin.metric')}</th><th>{t('aiadmin.target')}</th>
              {Object.keys(detail.metrics.configs).map((c) => <th key={c}>{t(`aiadmin.cfg.${c}`)}</th>)}</tr></thead>
            <tbody>{TARGET_KEYS.map((k) => (
              <tr key={k} className="border-t border-navy-800">
                <td className="py-1.5">{t(`aiadmin.m.${k}`)}</td>
                <td className="text-slate-400">≥ {pct(Object.values(detail.metrics!.configs).find((c) => c.targets)?.targets?.[k]?.target)}</td>
                {Object.entries(detail.metrics!.configs).map(([c, r]) => (
                  <td key={c}>{r.status !== 'completed' ? <span className="text-xs text-slate-500" title={r.reason}>{t('aiadmin.notRun')}</span>
                    : <span className={r.targets?.[k]?.met ? 'text-emerald-300' : 'text-red-300'}>{pct(r.overall?.[k])}</span>}</td>
                ))}
              </tr>))}</tbody>
          </table>
          {Object.entries(detail.metrics.configs).filter(([, r]) => r.per_language).map(([c, r]) => (
            <div key={c} className="mt-3">
              <div className="label">{t(`aiadmin.cfg.${c}`)} — {t('aiadmin.perLanguage')}</div>
              <table className="w-full text-xs"><thead><tr className="text-left text-slate-400"><th /><th>ko</th><th>vi</th><th>en</th></tr></thead>
                <tbody>{TARGET_KEYS.map((k) => (
                  <tr key={k} className="border-t border-navy-800"><td className="py-1">{t(`aiadmin.m.${k}`)}</td>
                    {['ko', 'vi', 'en'].map((l) => <td key={l}>{pct(r.per_language?.[l]?.[k])}</td>)}</tr>))}</tbody></table>
            </div>))}
          {Object.values(detail.metrics.configs).some((r) => r.status === 'not_run') && <p className="mt-2 text-xs text-amber-300">{t('aiadmin.notRunHint')}</p>}
        </div>
      )}
      {runs.data && runs.data.evaluations.length > 0 && (
        <ul className="text-xs text-slate-400">{runs.data.evaluations.slice(0, 6).map((e) => (
          <li key={e.id}>{new Date(e.created_at).toLocaleString()} · {e.model_label} · <Badge tone={e.status === 'completed' ? 'green' : e.status === 'failed' ? 'red' : 'slate'}>{e.status}</Badge>{e.error_message ? ` ${e.error_message}` : ''}</li>))}</ul>
      )}
    </section>
  )
}

export default function AIAdminPage() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4">
      <PageHeader title={t('aiadmin.title')} subtitle={t('aiadmin.sub')} />
      <Evaluations />
      <Models />
      <RagDocuments />
    </div>
  )
}
