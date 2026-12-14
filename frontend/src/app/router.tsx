import { lazy, Suspense, type ComponentType, type LazyExoticComponent } from 'react'
import { useTranslation } from 'react-i18next'
import { createBrowserRouter, Link, type RouteObject } from 'react-router-dom'

import type { Role } from '@/features/identity/domain/user'
import { GuestOnly, RequireAuth } from '@/features/identity/presentation/guards'
import { DashboardPage } from '@/features/identity/presentation/pages/dashboard-page'
import { LoginPage } from '@/features/identity/presentation/pages/login-page'
import { ForgotPasswordPage, ResetPasswordPage } from '@/features/identity/presentation/pages/password-reset-pages'
import { RegisterPage } from '@/features/identity/presentation/pages/register-page'
import { VerifyEmailPage } from '@/features/identity/presentation/pages/verify-email-page'
import { LoadingState } from '@/shared/ui/states'

import { LandingPage } from './landing-page'
import { AppLayout, AuthLayout } from './layout'

function NotFound() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4 py-16 text-center">
      <h1 className="text-2xl font-extrabold">{t('notFound.title')}</h1>
      <Link to="/" className="font-semibold text-accent underline-offset-4 hover:underline">{t('notFound.back')}</Link>
    </div>
  )
}

/** Page chargée à la demande (un fichier JS par groupe de pages) : le premier affichage reste léger. */
function load<M>(loader: () => Promise<M>, pick: (m: M) => ComponentType): LazyExoticComponent<ComponentType> {
  return lazy(async () => ({ default: pick(await loader()) }))
}

const exercises = () => import('@/features/exercises/presentation/pages')
const learning = () => import('@/features/learning/presentation/pages')
const community = () => import('@/features/community/presentation/pages')
const projects = () => import('@/features/projects/presentation/pages/projects-pages')
const admin = () => import('@/features/admin/presentation/pages')
const identity = () => import('@/features/identity/presentation/pages/lazy')

const P = {
  catalog: load(exercises, (m) => m.CatalogPage),
  workspace: load(exercises, (m) => m.WorkspacePage),
  submission: load(exercises, (m) => m.SubmissionPage),
  manageList: load(exercises, (m) => m.ManageListPage),
  editor: load(exercises, (m) => m.ExerciseEditorPage),
  submissions: load(exercises, (m) => m.ExerciseSubmissionsPage),
  live: load(exercises, (m) => m.LivePage),
  paths: load(learning, (m) => m.PathsPage),
  progress: load(learning, (m) => m.ProgressPage),
  leaderboard: load(learning, (m) => m.LeaderboardPage),
  students: load(learning, (m) => m.StudentsPage),
  student: load(learning, (m) => m.StudentDetailPage),
  teachers: load(learning, (m) => m.TeachersPage),
  community: load(community, (m) => m.CommunityPage),
  spaces: load(community, (m) => m.CommunitiesPage),
  space: load(community, (m) => m.CommunitySpacePage),
  communityRequests: load(community, (m) => m.CommunityRequestsPage),
  requestCommunity: load(community, (m) => m.RequestCommunityPage),
  topic: load(community, (m) => m.TopicPage),
  topicEditor: load(community, (m) => m.TopicEditorPage),
  inbox: load(community, (m) => m.InboxPage),
  thread: load(community, (m) => m.ThreadPage),
  projects: load(projects, (m) => m.ProjectsPage),
  project: load(projects, (m) => m.ProjectPage),
  projectEditor: load(projects, (m) => m.ProjectEditorPage),
  adminHome: load(admin, (m) => m.AdminDashboardPage),
  moderation: load(admin, (m) => m.ModerationPage),
  audit: load(admin, (m) => m.AuditPage),
  settings: load(admin, (m) => m.SettingsPage),
  importer: load(admin, (m) => m.ImportPage),
  profile: load(identity, (m) => m.ProfilePage),
  publicProfile: load(identity, (m) => m.PublicProfilePage),
  users: load(identity, (m) => m.AdminUsersPage),
}

const STAFF: Role[] = ['mentor', 'admin']
const ADMIN: Role[] = ['admin']

function auth(path: string, Page: ComponentType, roles?: Role[]): RouteObject {
  return {
    path,
    element: (
      <RequireAuth roles={roles}>
        <Suspense fallback={<LoadingState />}><Page /></Suspense>
      </RequireAuth>
    ),
  }
}

export const routes: RouteObject[] = [
  {
    element: <AuthLayout />,
    children: [
      { path: '/connexion', element: <GuestOnly><LoginPage /></GuestOnly> },
      { path: '/inscription', element: <GuestOnly><RegisterPage /></GuestOnly> },
      { path: '/verifier-email', element: <GuestOnly><VerifyEmailPage /></GuestOnly> },
      { path: '/mot-de-passe-oublie', element: <ForgotPasswordPage /> },
      { path: '/reinitialiser-mot-de-passe', element: <ResetPasswordPage /> },
    ],
  },
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <LandingPage /> },
      { path: '/tableau-de-bord', element: <RequireAuth><DashboardPage /></RequireAuth> },
      auth('/profil', P.profile),
      auth('/membres/:id', P.publicProfile),
      // exercices
      auth('/exercices', P.catalog),
      auth('/exercices/:id', P.workspace, ['student']),
      auth('/soumissions/:id', P.submission),
      auth('/gestion/exercices', P.manageList, STAFF),
      auth('/gestion/exercices/nouveau', P.editor, STAFF),
      auth('/gestion/exercices/:id', P.editor, STAFF),
      auth('/gestion/exercices/:id/soumissions', P.submissions, STAFF),
      auth('/gestion/exercices/:id/direct', P.live, STAFF),
      auth('/gestion/import', P.importer, STAFF),
      // parcours et suivi
      auth('/parcours', P.paths),
      auth('/progression', P.progress, ['student']),
      auth('/palmares', P.leaderboard),
      auth('/suivi', P.students, STAFF),
      auth('/suivi/etudiants/:id', P.student, STAFF),
      // communauté et projets
      auth('/communaute', P.community),
      auth('/communautes', P.spaces),
      auth('/communautes/demandes', P.communityRequests, STAFF),
      auth('/communautes/proposer', P.requestCommunity, STAFF),
      auth('/communautes/demandes/:id/modifier', P.requestCommunity, STAFF),
      auth('/communautes/:id', P.space),
      auth('/communaute/nouveau', P.topicEditor),
      auth('/communaute/:id', P.topic),
      auth('/communaute/:id/modifier', P.topicEditor),
      auth('/messages', P.inbox),
      auth('/messages/:exerciseId', P.thread),
      auth('/projets', P.projects),
      auth('/projets/nouveau', P.projectEditor),
      auth('/projets/:id', P.project),
      auth('/projets/:id/modifier', P.projectEditor),
      // modération et administration
      auth('/moderation', P.moderation, STAFF),
      auth('/admin', P.adminHome, ADMIN),
      auth('/admin/utilisateurs', P.users, ADMIN),
      auth('/admin/professeurs', P.teachers, ADMIN),
      auth('/admin/journal', P.audit, ADMIN),
      auth('/admin/reglages', P.settings, ADMIN),
      { path: '*', element: <NotFound /> },
    ],
  },
]

export const createAppRouter = () => createBrowserRouter(routes)
