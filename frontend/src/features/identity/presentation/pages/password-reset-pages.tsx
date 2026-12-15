import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router-dom'

import { Alert } from '@/shared/ui/alert'

import { AuthCard } from '../auth-card'

function BackToLogin() {
  const { t } = useTranslation()
  return (
    <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/connexion">
      {t('auth.backToLogin')}
    </Link>
  )
}

/** Aucun code n'est envoyé par e-mail : seul un administrateur réinitialise un mot de passe. */
export function ForgotPasswordPage() {
  const { t } = useTranslation()
  return (
    <AuthCard title={t('auth.forgotTitle')} footer={<BackToLogin />}>
      <Alert tone="info">{t('auth.resetByAdmin')}</Alert>
    </AuthCard>
  )
}

/** Anciens liens de réinitialisation : renvoient vers la page « Mot de passe oublié ». */
export function ResetPasswordPage() {
  return <Navigate to="/mot-de-passe-oublie" replace />
}
