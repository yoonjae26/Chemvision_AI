import { useTranslation } from 'react-i18next'
import { api, del } from '../../services/api'
import { ErrorBox, PageHeader, Spinner, Stat, useApi } from '../../components/ui'

interface Overview {
  organization: { id: string; name: string; join_code: string; plan: string; type: string }
  counts: { teachers: number; students: number; admins: number; classrooms: number }
  usage: { ai_messages: number; calculations: number; lessons: number }
  members: { id: string; display_name: string; email: string; role: string; joined_at: string }[]
}

export default function AdminPage() {
  const { t } = useTranslation()
  const { data, error, loading, reload } = useApi<Overview>(() => api('/organizations/me/overview'))
  if (loading) return <Spinner />
  if (!data) return <ErrorBox error={error} />
  return (
    <div className="space-y-4">
      <PageHeader title={`${t('admin.title')}: ${data.organization.name}`} subtitle={`${t('admin.plan')}: ${data.organization.plan}`} />
      <section className="card">
        <div className="label">{t('admin.code')}</div>
        <div className="font-mono text-3xl tracking-[0.3em] text-cyan-200">{data.organization.join_code}</div>
        <p className="muted mt-1">{t('admin.codeHint')}</p>
      </section>
      <div className="grid grid-cols-2 gap-2 md:grid-cols-4 lg:grid-cols-7">
        <Stat label={t('admin.teachers')} value={data.counts.teachers} /><Stat label={t('admin.students')} value={data.counts.students} />
        <Stat label={t('admin.classrooms')} value={data.counts.classrooms} /><Stat label={t('roles.institution_admin')} value={data.counts.admins} />
        <Stat label={t('admin.aiMessages')} value={data.usage.ai_messages} /><Stat label={t('admin.calculations')} value={data.usage.calculations} />
        <Stat label={t('admin.lessons')} value={data.usage.lessons} />
      </div>
      <section className="card overflow-x-auto">
        <h2 className="h2 mb-2">{t('admin.members')}</h2>
        <table className="w-full text-sm">
          <thead><tr className="text-left text-slate-400"><th>{t('auth.displayName')}</th><th>{t('auth.email')}</th><th>{t('auth.role')}</th><th>{t('admin.joined')}</th><th /></tr></thead>
          <tbody>{data.members.map((m) => (
            <tr key={m.id} className="border-t border-navy-800">
              <td className="py-1.5">{m.display_name}</td><td className="text-slate-400">{m.email}</td><td>{t(`roles.${m.role}`)}</td>
              <td className="text-slate-400">{new Date(m.joined_at).toLocaleDateString()}</td>
              <td className="text-right">{m.role !== 'institution_admin' && <button className="text-xs text-red-300 hover:underline" onClick={async () => { await del(`/organizations/me/members/${m.id}`); reload() }}>{t('common.remove')}</button>}</td>
            </tr>))}</tbody>
        </table>
      </section>
    </div>
  )
}
