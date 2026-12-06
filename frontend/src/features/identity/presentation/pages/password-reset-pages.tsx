import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router-dom'
import type { z } from 'zod'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { FormField } from '@/shared/ui/form-field'
import { Input } from '@/shared/ui/input'

import { AuthCard } from '../auth-card'
import { useConfirmPasswordReset, useRequestPasswordReset } from '../hooks'
import { forgotSchema, resetSchema } from '../schemas'

function BackToLogin() {
  const { t } = useTranslation()
  return (
    <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/connexion">
      {t('auth.backToLogin')}
    </Link>
  )
}

export function ForgotPasswordPage() {
  const { t } = useTranslation()
  const request = useRequestPasswordReset()
  const { register, handleSubmit, formState } = useForm<z.infer<typeof forgotSchema>>({ resolver: zodResolver(forgotSchema) })

  return (
    <AuthCard title={t('auth.forgotTitle')} subtitle={t('auth.forgotSubtitle')} footer={<BackToLogin />}>
      {request.isSuccess ? (
        <Alert tone="success">{t('auth.forgotSent')}</Alert>
      ) : (
        <form noValidate onSubmit={handleSubmit(({ email }) => request.mutate(email))} className="space-y-4">
          {request.isError && <Alert tone="error">{errorMessage(request.error, t)}</Alert>}
          <FormField label={t('auth.email')} error={formState.errors.email?.message && t(formState.errors.email.message)}>
            <Input type="email" autoComplete="email" {...register('email')} />
          </FormField>
          <Button type="submit" className="w-full" loading={request.isPending}>
            {t('auth.forgotSubmit')}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}

export function ResetPasswordPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const uid = params.get('uid')
  const token = params.get('token')
  const confirm = useConfirmPasswordReset()
  const { register, handleSubmit, formState } = useForm<z.infer<typeof resetSchema>>({ resolver: zodResolver(resetSchema) })

  if (!uid || !token) {
    return (
      <AuthCard title={t('auth.resetTitle')} footer={<BackToLogin />}>
        <Alert tone="error">{t('auth.resetInvalid')}</Alert>
      </AuthCard>
    )
  }
  return (
    <AuthCard title={t('auth.resetTitle')} footer={<BackToLogin />}>
      {confirm.isSuccess ? (
        <Alert tone="success">{t('auth.resetDone')}</Alert>
      ) : (
        <form noValidate onSubmit={handleSubmit(({ password }) => confirm.mutate({ uid, token, password }))} className="space-y-4">
          {confirm.isError && <Alert tone="error">{errorMessage(confirm.error, t)}</Alert>}
          <FormField
            label={t('auth.newPassword')}
            hint={t('auth.passwordHint')}
            error={formState.errors.password?.message && t(formState.errors.password.message)}
          >
            <Input type="password" autoComplete="new-password" {...register('password')} />
          </FormField>
          <Button type="submit" className="w-full" loading={confirm.isPending}>
            {t('auth.resetSubmit')}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}
