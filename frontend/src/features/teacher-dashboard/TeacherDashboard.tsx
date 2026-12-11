import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../../services/api'
import { useSession } from '../../stores/session'
import type { Classroom, Lesson, Quiz } from '../../types'
import { PageHeader, Spinner, useApi } from '../../components/ui'

export default function TeacherDashboard() {
  const { t } = useTranslation()
  const user = useSession((s) => s.user)
  const lessons = useApi<{ items: Lesson[] }>(() => api('/teacher/lessons?limit=5'))
  const quizzes = useApi<{ items: Quiz[] }>(() => api('/teacher/quizzes'))
  const classes = useApi<{ items: Classroom[] }>(() => api('/classrooms'))
  const box = (title: string, to: string, loading: boolean, items: { id: string; label: string; sub: string; to: string }[]) => (
    <section className="card">
      <div className="mb-2 flex items-center justify-between"><h2 className="h2">{title}</h2><Link to={to} className="text-sm text-cyan-300 hover:underline">→</Link></div>
      {loading ? <Spinner /> : items.length ? (
        <ul className="space-y-1">{items.map((i) => (
          <li key={i.id}><Link to={i.to} className="block rounded-md px-2 py-1.5 hover:bg-navy-800"><div className="text-sm text-white">{i.label}</div><div className="text-xs text-slate-400">{i.sub}</div></Link></li>
        ))}</ul>
      ) : <p className="muted">{t('common.none')}</p>}
    </section>
  )
  return (
    <div className="space-y-4">
      <PageHeader title={t('dashboard.hello', { name: user?.display_name })} subtitle={t('teacher.welcome')}>
        <Link className="btn-ai" to="/teacher/lessons">✦ {t('nav.lessons')}</Link>
        <Link className="btn-ai" to="/teacher/quizzes">? {t('nav.quizzes')}</Link>
      </PageHeader>
      <div className="grid gap-4 lg:grid-cols-3">
        {box(t('teacher.recentLessons'), '/teacher/lessons', lessons.loading, (lessons.data?.items ?? []).map((l) => ({ id: l.id, label: l.content.lesson_title, sub: `${t(`levels.${l.educational_level}`)} · ${l.language}`, to: `/teacher/lessons/${l.id}` })))}
        {box(t('teacher.recentQuizzes'), '/teacher/quizzes', quizzes.loading, (quizzes.data?.items ?? []).slice(0, 5).map((q) => ({ id: q.id, label: q.title, sub: `${q.questions.length} Q`, to: '/teacher/quizzes' })))}
        {box(t('teacher.classes'), '/teacher/classes', classes.loading, (classes.data?.items ?? []).map((c) => ({ id: c.id, label: c.name, sub: `${c.student_count} ${t('teacher.students')} · ${c.join_code}`, to: `/teacher/classes/${c.id}` })))}
      </div>
    </div>
  )
}
