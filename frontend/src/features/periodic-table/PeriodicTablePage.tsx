import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { CATEGORY_COLORS, CATEGORY_MARK } from '../../lib/chem'
import { getElements } from '../../services/data'
import type { Element } from '../../types'
import { ErrorBox, PageHeader, Spinner, useApi, useL10n } from '../../components/ui'

const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/đ/g, 'd').replace(/[̀-ͯ]/g, '')

/** Grid position: lanthanides/actinides go to rows 9 and 10. */
function position(e: Element): { row: number; col: number } {
  const z = e.atomic_number
  if (z >= 57 && z <= 71) return { row: 9, col: z - 57 + 3 }
  if (z >= 89 && z <= 103) return { row: 10, col: z - 89 + 3 }
  return { row: e.period, col: e.group ?? 3 }
}

export default function PeriodicTablePage() {
  const { t } = useTranslation()
  const l10n = useL10n()
  const { data, error, loading } = useApi(getElements)
  const [q, setQ] = useState('')
  const [cat, setCat] = useState('')

  const matches = useMemo(() => {
    if (!data) return new Set<number>()
    const fq = fold(q.trim())
    return new Set(data.filter((e) => {
      if (cat && e.category !== cat) return false
      if (!fq) return true
      if (/^\d+$/.test(fq)) return e.atomic_number === Number(fq)
      return e.symbol.toLowerCase() === fq || Object.values(e.name).some((n) => fold(n).includes(fq))
    }).map((e) => e.atomic_number))
  }, [data, q, cat])

  const categories = useMemo(() => [...new Set((data ?? []).map((e) => e.category))], [data])
  const filtering = q.trim() !== '' || cat !== ''

  return (
    <div>
      <PageHeader title={t('pt.title')} subtitle={t('pt.subtitle')}>
        <input aria-label={t('common.search')} className="input !w-64" placeholder={t('pt.searchPlaceholder')} value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label={t('pt.filter')} className="input !w-auto" value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">{t('pt.filter')}: {t('common.all')}</option>
          {categories.map((c) => <option key={c} value={c}>{t(`categories.${c}`)}</option>)}
        </select>
      </PageHeader>
      {loading && <Spinner label={t('common.loading')} />}
      <ErrorBox error={error} />
      {data && (
        <>
          {filtering && matches.size === 0 && <p className="muted mb-3">{t('pt.noResults')}</p>}
          {filtering && matches.size > 0 && matches.size <= 12 && (
            <div className="mb-3 flex flex-wrap gap-2">
              {data.filter((e) => matches.has(e.atomic_number)).map((e) => (
                <Link key={e.symbol} to={`/elements/${e.atomic_number}`} className="chip border-cyan-400/50 text-cyan-100">{e.atomic_number} · {e.symbol} · {l10n(e.name)}</Link>
              ))}
            </div>
          )}
          <div className="overflow-x-auto pb-2">
            <div className="grid min-w-[1050px] gap-1" style={{ gridTemplateColumns: 'repeat(18, minmax(0, 1fr))', gridTemplateRows: 'repeat(7, auto) 14px repeat(2, auto)' }}>
              {data.map((e) => {
                const { row, col } = position(e)
                const dim = filtering && !matches.has(e.atomic_number)
                return (
                  <Link key={e.atomic_number} to={`/elements/${e.atomic_number}`} style={{ gridRow: row, gridColumn: col }}
                    title={`${l10n(e.name)} — ${t(`categories.${e.category}`)}`}
                    className={`relative rounded-md border px-1 py-1 text-center transition hover:z-10 hover:scale-110 hover:shadow-lg ${CATEGORY_COLORS[e.category] ?? 'border-slate-600'} ${dim ? 'opacity-15' : ''}`}>
                    <div className="flex justify-between text-[9px] leading-none opacity-80"><span>{e.atomic_number}</span><span aria-hidden>{CATEGORY_MARK[e.category]}</span></div>
                    <div className="text-lg font-bold leading-tight text-white">{e.symbol}</div>
                    <div className="truncate text-[9px] leading-tight">{l10n(e.name)}</div>
                    <div className="text-[9px] leading-tight opacity-70">{e.atomic_mass_is_estimate ? `[${Math.round(e.atomic_mass)}]` : e.atomic_mass}</div>
                  </Link>
                )
              })}
              <div style={{ gridRow: 6, gridColumn: 3 }} className="flex items-center justify-center rounded-md border border-dashed border-pink-400/40 text-[10px] text-pink-200">57–71</div>
              <div style={{ gridRow: 7, gridColumn: 3 }} className="flex items-center justify-center rounded-md border border-dashed border-fuchsia-400/40 text-[10px] text-fuchsia-200">89–103</div>
              <div style={{ gridRow: 9, gridColumn: '1 / span 2' }} className="flex items-center justify-end pr-2 text-[11px] text-pink-200">{t('pt.lanthanides')}</div>
              <div style={{ gridRow: 10, gridColumn: '1 / span 2' }} className="flex items-center justify-end pr-2 text-[11px] text-fuchsia-200">{t('pt.actinides')}</div>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap gap-2" aria-label="Legend">
            {categories.map((c) => (
              <button key={c} onClick={() => setCat(cat === c ? '' : c)} aria-pressed={cat === c}
                className={`chip ${CATEGORY_COLORS[c]} ${cat === c ? 'ring-2 ring-cyan-300' : ''}`}>
                <b>{CATEGORY_MARK[c]}</b> {t(`categories.${c}`)}
              </button>
            ))}
          </div>
          <p className="mt-3 text-xs text-slate-500">[ ] = {t('pt.estimate')}</p>
        </>
      )}
    </div>
  )
}
