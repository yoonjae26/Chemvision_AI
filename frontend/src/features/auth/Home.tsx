import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { useSession } from '../../stores/session'

const MiniMolecule = lazy(() => import('../molecule-viewer/HeroMolecule'))

export default function Home() {
  const { t } = useTranslation()
  const user = useSession((s) => s.user)
  const features = [
    ['▦', 'f1', '/periodic-table'], ['⬡', 'f2', '/molecules'], ['∑', 'f3', '/mole'],
    ['⇄', 'f4', '/reactions'], ['✦', 'f5', '/tutor'], ['☰', 'f6', '/teacher'],
  ]
  return (
    <div className="space-y-8">
      <section className="grid items-center gap-6 rounded-2xl border border-navy-700 bg-gradient-to-br from-navy-900 via-navy-900 to-violet-950/40 p-6 md:grid-cols-2 md:p-10">
        <div>
          <p className="mb-2 text-sm font-medium text-cyan-300">{t('app.slogan')}</p>
          <h1 className="text-3xl font-bold leading-tight text-white md:text-4xl">{t('home.heroTitle')}</h1>
          <p className="mt-4 text-slate-300">{t('home.heroText')}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link to={user ? (user.role === 'student' ? '/dashboard' : '/teacher') : '/register'} className="btn-primary">{t('home.start')}</Link>
            <Link to="/periodic-table" className="btn-ghost">{t('home.explore')}</Link>
          </div>
        </div>
        <div className="h-64 md:h-80">
          <Suspense fallback={null}><MiniMolecule /></Suspense>
        </div>
      </section>
      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {features.map(([icon, key, to]) => (
          <Link key={key} to={to} className="card group flex gap-3 transition hover:border-cyan-500/50">
            <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-cyan-500/10 text-lg text-cyan-300 group-hover:bg-cyan-500/20">{icon}</span>
            <span className="text-sm text-slate-200">{t(`home.${key}`)}</span>
          </Link>
        ))}
      </section>
      <p className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-4 text-sm text-emerald-100">✓ {t('home.principle')}</p>
    </div>
  )
}
