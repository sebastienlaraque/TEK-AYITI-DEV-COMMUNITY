import { useTranslation } from 'react-i18next'
import { createBrowserRouter, Link, type RouteObject } from 'react-router-dom'

import { CatalogPage } from '@/features/exercises/presentation/pages/catalog-page'
import { ExerciseEditorPage } from '@/features/exercises/presentation/pages/exercise-editor-page'
import { ExerciseSubmissionsPage } from '@/features/exercises/presentation/pages/exercise-submissions-page'
import { ManageListPage } from '@/features/exercises/presentation/pages/manage-list-page'
import { SubmissionPage } from '@/features/exercises/presentation/pages/submission-page'
import { WorkspacePage } from '@/features/exercises/presentation/pages/workspace-page'
import { GuestOnly, RequireAuth } from '@/features/identity/presentation/guards'
import { AdminUsersPage } from '@/features/identity/presentation/pages/admin-users-page'
import { DashboardPage } from '@/features/identity/presentation/pages/dashboard-page'
import { LoginPage } from '@/features/identity/presentation/pages/login-page'
import { ForgotPasswordPage, ResetPasswordPage } from '@/features/identity/presentation/pages/password-reset-pages'
import { ProfilePage } from '@/features/identity/presentation/pages/profile-page'
import { RegisterPage } from '@/features/identity/presentation/pages/register-page'

import { LandingPage } from './landing-page'
import { AppLayout } from './layout'

function NotFound() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4 py-16 text-center">
      <h1 className="text-2xl font-extrabold">{t('notFound.title')}</h1>
      <Link to="/" className="font-semibold text-accent underline-offset-4 hover:underline">{t('notFound.back')}</Link>
    </div>
  )
}

export const routes: RouteObject[] = [
  {
    element: <AppLayout />,
    children: [
      { path: '/', element: <LandingPage /> },
      { path: '/connexion', element: <GuestOnly><LoginPage /></GuestOnly> },
      { path: '/inscription', element: <GuestOnly><RegisterPage /></GuestOnly> },
      { path: '/mot-de-passe-oublie', element: <ForgotPasswordPage /> },
      { path: '/reinitialiser-mot-de-passe', element: <ResetPasswordPage /> },
      { path: '/tableau-de-bord', element: <RequireAuth><DashboardPage /></RequireAuth> },
      { path: '/profil', element: <RequireAuth><ProfilePage /></RequireAuth> },
      { path: '/exercices', element: <RequireAuth><CatalogPage /></RequireAuth> },
      { path: '/exercices/:id', element: <RequireAuth roles={['student']}><WorkspacePage /></RequireAuth> },
      { path: '/soumissions/:id', element: <RequireAuth><SubmissionPage /></RequireAuth> },
      { path: '/gestion/exercices', element: <RequireAuth roles={['mentor', 'admin']}><ManageListPage /></RequireAuth> },
      { path: '/gestion/exercices/nouveau', element: <RequireAuth roles={['mentor', 'admin']}><ExerciseEditorPage /></RequireAuth> },
      { path: '/gestion/exercices/:id', element: <RequireAuth roles={['mentor', 'admin']}><ExerciseEditorPage /></RequireAuth> },
      { path: '/gestion/exercices/:id/soumissions', element: <RequireAuth roles={['mentor', 'admin']}><ExerciseSubmissionsPage /></RequireAuth> },
      { path: '/admin/utilisateurs', element: <RequireAuth roles={['admin']}><AdminUsersPage /></RequireAuth> },
      { path: '*', element: <NotFound /> },
    ],
  },
]

export const createAppRouter = () => createBrowserRouter(routes)
