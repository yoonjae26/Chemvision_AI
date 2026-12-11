import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { ErrorBox, Field } from '../../components/ui'
import { post } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Level, Role } from '../../types'

export default function Register() {
  const { t } = useTranslation()
  const { setAuth, language, level: lvl } = useSession()
  const nav = useNavigate()
  const [f, setF] = useState({ email: '', password: '', display_name: '', role: 'student' as Role, educational_level: lvl as Level,
    organization_name: '', organization_code: '' })
  const [error, setError] = useState<unknown>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const r = await post('/auth/register', {
        ...f, preferred_language: language,
        organization_name: f.organization_name || null, organization_code: f.organization_code || null,
      })
      setAuth(r.user, r.access_token, r.refresh_token)
      nav(r.user.role === 'student' ? '/dashboard' : r.user.role === 'institution_admin' ? '/admin' : '/teacher')
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="card mx-auto mt-6 max-w-lg space-y-4 p-6">
      <h1 className="h1">{t('auth.registerTitle')}</h1>
      <fieldset>
        <legend className="label">{t('auth.role')}</legend>
        <div className="grid grid-cols-3 gap-2">
          {(['student', 'teacher', 'institution_admin'] as Role[]).map((r) => (
            <label key={r} className={`cursor-pointer rounded-lg border px-2 py-2 text-center text-sm ${f.role === r ? 'border-cyan-400 bg-cyan-500/10 text-white' : 'border-navy-600 text-slate-300'}`}>
              <input type="radio" name="role" className="sr-only" checked={f.role === r} onChange={() => setF({ ...f, role: r })} />
              {f.role === r ? '● ' : '○ '}{t(`roles.${r}`)}
            </label>
          ))}
        </div>
      </fieldset>
      <Field label={t('auth.displayName')} id="dn"><input id="dn" className="input" required maxLength={80} value={f.display_name} onChange={set('display_name')} /></Field>
      <Field label={t('auth.email')} id="em"><input id="em" className="input" type="email" autoComplete="email" required value={f.email} onChange={set('email')} /></Field>
      <Field label={t('auth.password')} id="pw" hint={t('auth.passwordHint')}><input id="pw" className="input" type="password" autoComplete="new-password" minLength={8} required value={f.password} onChange={set('password')} /></Field>
      <Field label={t('common.level')} id="lv">
        <select id="lv" className="input" value={f.educational_level} onChange={set('educational_level')}>
          {(['middle_school', 'high_school', 'university'] as Level[]).map((l) => <option key={l} value={l}>{t(`levels.${l}`)}</option>)}
        </select>
      </Field>
      {f.role === 'institution_admin'
        ? <Field label={t('auth.orgName')} id="on"><input id="on" className="input" required value={f.organization_name} onChange={set('organization_name')} /></Field>
        : <Field label={t('auth.orgCode')} id="oc" hint={t('auth.orgCodeHint')}><input id="oc" className="input uppercase" value={f.organization_code} onChange={set('organization_code')} /></Field>}
      <p className="text-xs text-slate-500">{t('auth.privacy')}</p>
      <ErrorBox error={error} />
      <button className="btn-primary w-full" disabled={busy}>{busy ? t('common.loading') : t('nav.register')}</button>
      <p className="muted text-center">{t('auth.haveAccount')} <Link className="text-cyan-300 hover:underline" to="/login">{t('nav.login')}</Link></p>
    </form>
  )
}
