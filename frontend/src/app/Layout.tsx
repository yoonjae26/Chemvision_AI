import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { NavLink, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { api, patch } from '../services/api'
import { useSession } from '../stores/session'
import type { Language, Level, User } from '../types'

type Item = { to: string; key: string; icon: string; auth?: boolean }

const STUDENT: Item[] = [
  { to: '/dashboard', key: 'dashboard', icon: '⌂', auth: true },
  { to: '/periodic-table', key: 'periodicTable', icon: '▦' },
  { to: '/atom', key: 'atom', icon: '⚛' },
  { to: '/molecules', key: 'molecules', icon: '⬡' },
  { to: '/mole', key: 'mole', icon: '∑' },
  { to: '/reactions', key: 'reactions', icon: '⇄' },
  { to: '/lab', key: 'lab', icon: '⚗' },
  { to: '/tutor', key: 'tutor', icon: '✦', auth: true },
  { to: '/practice', key: 'practice', icon: '✎', auth: true },
  { to: '/progress', key: 'progress', icon: '▲', auth: true },
  { to: '/classes', key: 'classes', icon: '☰', auth: true },
]
const TEACHER: Item[] = [
  { to: '/teacher', key: 'teacherDashboard', icon: '⌂' },
  { to: '/teacher/lessons', key: 'lessons', icon: '✦' },
  { to: '/teacher/presentations', key: 'presentations', icon: '▣' },
  { to: '/teacher/quizzes', key: 'quizzes', icon: '?' },
  { to: '/teacher/worksheets', key: 'worksheets', icon: '✐' },
  { to: '/teacher/simulations', key: 'simulations', icon: '▶' },
  { to: '/teacher/classes', key: 'classrooms', icon: '☰' },
]

export default function Layout() {
  const { t } = useTranslation()
  const { user, language, level, setLanguage, setLevel, logout, setUser } = useSession()
  const [params, setParams] = useSearchParams()
  const present = params.get('present') === '1'
  const [open, setOpen] = useState(false)
  const [aiStatus, setAiStatus] = useState<{ mode: string; provider: string | null } | null>(null)
  const nav = useNavigate()
  const loc = useLocation()

  useEffect(() => { setOpen(false) }, [loc.pathname])
  useEffect(() => { api('/ai/status').then(setAiStatus).catch(() => setAiStatus(null)) }, [])

  const persist = (body: Partial<{ preferred_language: Language; educational_level: Level }>) => {
    if (user) patch<User>('/users/me', body).then(setUser).catch(() => undefined)
  }

  const togglePresent = () => {
    const p = new URLSearchParams(params)
    if (present) p.delete('present'); else p.set('present', '1')
    setParams(p)
    if (!present) document.documentElement.requestFullscreen?.().catch(() => undefined)
    else if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined)
  }

  const isTeacher = user && (user.role === 'teacher' || user.role === 'institution_admin')
  const link = (it: Item) => (
    <NavLink key={it.to} to={it.to} end={it.to === '/teacher'}
      className={({ isActive }) => `flex items-center gap-2.5 rounded-lg px-3 py-1.5 text-sm transition ${isActive ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-300 hover:bg-navy-800 hover:text-white'}`}>
      <span aria-hidden className="w-4 text-center text-xs opacity-80">{it.icon}</span>{t(`nav.${it.key}`)}
    </NavLink>
  )

  if (present) {
    return (
      <div className="min-h-full bg-navy-950 p-4">
        <button className="btn-ghost no-print fixed right-4 top-4 z-50" onClick={togglePresent}>✕ {t('nav.exitPresent')}</button>
        <main id="main" className="mx-auto max-w-[1600px]"><Outlet /></main>
      </div>
    )
  }

  return (
    <div className="flex min-h-full">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 btn-primary">{t('app.skip')}</a>
      <aside className={`fixed inset-y-0 left-0 z-40 w-60 shrink-0 overflow-y-auto border-r border-navy-800 bg-navy-900 p-3 transition-transform lg:static lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}
        aria-label="Main navigation">
        <NavLink to="/" className="mb-4 flex items-center gap-2 px-2 py-1">
          <img src="/favicon.svg" alt="" className="h-8 w-8" />
          <div>
            <div className="font-semibold text-white">ChemVision <span className="text-violet-300">AI</span></div>
            <div className="text-[10px] text-slate-400">{t('app.slogan')}</div>
          </div>
        </NavLink>
        <div className="mb-1 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t('nav.student')}</div>
        <nav className="space-y-0.5">{STUDENT.filter((i) => !i.auth || user).map(link)}</nav>
        {isTeacher && (<>
          <div className="mb-1 mt-4 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t('nav.teacher')}</div>
          <nav className="space-y-0.5">{TEACHER.map(link)}</nav>
        </>)}
        {user?.role === 'institution_admin' && (<>
          <div className="mb-1 mt-4 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{t('nav.institution')}</div>
          <nav className="space-y-0.5">{link({ to: '/admin', key: 'admin', icon: '◎' })}{link({ to: '/admin/ai', key: 'aiAdmin', icon: '⚙' })}</nav>
        </>)}
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/50 lg:hidden" onClick={() => setOpen(false)} aria-hidden />}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-20 flex items-center gap-2 border-b border-navy-800 bg-navy-950/90 px-3 py-2 backdrop-blur sm:px-5">
          <button className="btn-ghost lg:hidden" onClick={() => setOpen(true)} aria-label={t('nav.menu')}>☰</button>
          <div className="flex-1" />
          {aiStatus && (
            <span className={`chip hidden sm:inline-flex ${aiStatus.mode === 'llm' ? 'border-violet-400/50 text-violet-200' : 'border-emerald-400/40 text-emerald-200'}`}
              title={aiStatus.mode === 'llm' ? '' : t('tutor.offline')}>
              {aiStatus.mode === 'llm' ? `✦ ${t('common.aiMode', { provider: aiStatus.provider })}` : `✓ ${t('common.offlineMode')}`}
            </span>
          )}
          <select aria-label={t('common.level')} className="input !w-auto !py-1.5" value={level}
            onChange={(e) => { setLevel(e.target.value as Level); persist({ educational_level: e.target.value as Level }) }}>
            {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}
          </select>
          <select aria-label={t('common.language')} className="input !w-auto !py-1.5" value={language}
            onChange={(e) => { setLanguage(e.target.value as Language); persist({ preferred_language: e.target.value as Language }) }}>
            {(['ko', 'vi', 'en'] as Language[]).map((l) => <option key={l} value={l}>{t(`langs.${l}`)}</option>)}
          </select>
          <button className="btn-ghost hidden md:inline-flex" onClick={togglePresent} title={t('nav.present')}>⛶</button>
          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden text-sm text-slate-300 md:inline">{user.display_name} · <span className="text-slate-500">{t(`roles.${user.role}`)}</span></span>
              <button className="btn-ghost" onClick={() => { logout(); nav('/') }}>{t('nav.logout')}</button>
            </div>
          ) : (
            <div className="flex gap-2">
              <NavLink className="btn-ghost" to="/login">{t('nav.login')}</NavLink>
              <NavLink className="btn-primary" to="/register">{t('nav.register')}</NavLink>
            </div>
          )}
        </header>
        <main id="main" className="mx-auto w-full max-w-7xl flex-1 px-3 py-5 sm:px-6"><Outlet /></main>
      </div>
    </div>
  )
}
