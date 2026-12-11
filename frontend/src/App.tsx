import { lazy, Suspense, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Layout from './app/Layout'
import { Spinner } from './components/ui'
import { useSession } from './stores/session'
import type { Role } from './types'

const Home = lazy(() => import('./features/auth/Home'))
const Login = lazy(() => import('./features/auth/Login'))
const Register = lazy(() => import('./features/auth/Register'))
const Dashboard = lazy(() => import('./features/auth/Dashboard'))
const PeriodicTable = lazy(() => import('./features/periodic-table/PeriodicTablePage'))
const ElementDetail = lazy(() => import('./features/periodic-table/ElementDetailPage'))
const AtomPage = lazy(() => import('./features/atom-viewer/AtomPage'))
const MoleculePage = lazy(() => import('./features/molecule-viewer/MoleculePage'))
const MolePage = lazy(() => import('./features/mole-calculator/MolePage'))
const ReactionPage = lazy(() => import('./features/reaction-explorer/ReactionPage'))
const LabPage = lazy(() => import('./features/virtual-lab/LabPage'))
const TutorPage = lazy(() => import('./features/ai-tutor/TutorPage'))
const PracticePage = lazy(() => import('./features/practice/PracticePage'))
const ProgressPage = lazy(() => import('./features/practice/ProgressPage'))
const ClassesPage = lazy(() => import('./features/classroom/StudentClassesPage'))
const AssignmentPage = lazy(() => import('./features/classroom/AssignmentPage'))
const TeacherDashboard = lazy(() => import('./features/teacher-dashboard/TeacherDashboard'))
const LessonsPage = lazy(() => import('./features/teacher-dashboard/LessonsPage'))
const LessonEditor = lazy(() => import('./features/teacher-dashboard/LessonEditor'))
const QuizzesPage = lazy(() => import('./features/teacher-dashboard/QuizzesPage'))
const PresentationsPage = lazy(() => import('./features/presentations/PresentationsPage'))
const PresentationEditor = lazy(() => import('./features/presentations/PresentationEditor'))
const SimulationsPage = lazy(() => import('./features/teacher-dashboard/SimulationsPage'))
const TeacherClasses = lazy(() => import('./features/classroom/TeacherClassesPage'))
const ClassroomDetail = lazy(() => import('./features/classroom/ClassroomDetailPage'))
const AdminPage = lazy(() => import('./features/admin/AdminPage'))
const AIAdminPage = lazy(() => import('./features/admin/AIAdminPage'))
const WorksheetsPage = lazy(() => import('./features/teacher-dashboard/WorksheetsPage'))

function RequireAuth({ children, roles }: { children: ReactNode; roles?: Role[] }) {
  const user = useSession((s) => s.user)
  const loc = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />
  if (roles && !roles.includes(user.role)) return <Navigate to="/dashboard" replace />
  return <>{children}</>
}

const T: Role[] = ['teacher', 'institution_admin']

export default function App() {
  const { t } = useTranslation()
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="p-8"><Spinner label={t('common.loading')} /></div>}>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Home />} />
            <Route path="login" element={<Login />} />
            <Route path="register" element={<Register />} />
            <Route path="periodic-table" element={<PeriodicTable />} />
            <Route path="elements/:z" element={<ElementDetail />} />
            <Route path="atom" element={<AtomPage />} />
            <Route path="molecules" element={<MoleculePage />} />
            <Route path="mole" element={<MolePage />} />
            <Route path="reactions" element={<ReactionPage />} />
            <Route path="lab" element={<LabPage />} />
            <Route path="dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
            <Route path="tutor" element={<RequireAuth><TutorPage /></RequireAuth>} />
            <Route path="practice" element={<RequireAuth><PracticePage /></RequireAuth>} />
            <Route path="progress" element={<RequireAuth><ProgressPage /></RequireAuth>} />
            <Route path="classes" element={<RequireAuth><ClassesPage /></RequireAuth>} />
            <Route path="classes/:cid/assignments/:aid" element={<RequireAuth><AssignmentPage /></RequireAuth>} />
            <Route path="teacher" element={<RequireAuth roles={T}><TeacherDashboard /></RequireAuth>} />
            <Route path="teacher/lessons" element={<RequireAuth roles={T}><LessonsPage /></RequireAuth>} />
            <Route path="teacher/lessons/:id" element={<RequireAuth roles={T}><LessonEditor /></RequireAuth>} />
            <Route path="teacher/quizzes" element={<RequireAuth roles={T}><QuizzesPage /></RequireAuth>} />
            <Route path="teacher/worksheets" element={<RequireAuth roles={T}><WorksheetsPage /></RequireAuth>} />
            <Route path="teacher/presentations" element={<RequireAuth roles={T}><PresentationsPage /></RequireAuth>} />
            <Route path="teacher/presentations/:id" element={<RequireAuth roles={T}><PresentationEditor /></RequireAuth>} />
            <Route path="teacher/simulations" element={<SimulationsPage />} />
            <Route path="teacher/classes" element={<RequireAuth roles={T}><TeacherClasses /></RequireAuth>} />
            <Route path="teacher/classes/:id" element={<RequireAuth roles={T}><ClassroomDetail /></RequireAuth>} />
            <Route path="admin" element={<RequireAuth roles={['institution_admin']}><AdminPage /></RequireAuth>} />
            <Route path="admin/ai" element={<RequireAuth roles={['institution_admin']}><AIAdminPage /></RequireAuth>} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
