import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { ErrorBox, Field } from '../../components/ui'
import { post } from '../../services/api'
import { useSession } from '../../stores/session'

export default function Login() {
  const { t } = useTranslation()
  const setAuth = useSession((s) => s.setAuth)
  const nav = useNavigate()
  const loc = useLocation() as { state?: { from?: string } }
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await post('/auth/login', { email, password })
      setAuth(r.user, r.access_token, r.refresh_token)
      nav(loc.state?.from ?? (r.user.role === 'student' ? '/dashboard' : '/teacher'))
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="card mx-auto mt-8 max-w-md space-y-4 p-6">
      <h1 className="h1">{t('auth.loginTitle')}</h1>
      <Field label={t('auth.email')} id="email"><input id="email" className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
      <Field label={t('auth.password')} id="pw"><input id="pw" className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
      <ErrorBox error={error} />
      <button className="btn-primary w-full" disabled={busy}>{busy ? t('common.loading') : t('nav.login')}</button>
      <p className="muted text-center">{t('auth.noAccount')} <Link className="text-cyan-300 hover:underline" to="/register">{t('nav.register')}</Link></p>
    </form>
  )
}
