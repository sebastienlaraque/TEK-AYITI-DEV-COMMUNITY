import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, Navigate } from 'react-router-dom'
import type { z } from 'zod'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { FormField } from '@/shared/ui/form-field'
import { Input } from '@/shared/ui/input'
import { LoadingState } from '@/shared/ui/states'

import { AuthCard } from '../auth-card'
import { useAuthOptions, useConfirmPasswordReset, useRequestPasswordReset } from '../hooks'
import { forgotSchema, resetSchema } from '../schemas'
import { otpInputProps, useCooldown } from './verify-email-page'

function BackToLogin() {
  const { t } = useTranslation()
  return (
    <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/connexion">
      {t('auth.backToLogin')}
    </Link>
  )
}

/** Étape 2 : code reçu par e-mail + nouveau mot de passe. */
function ResetWithCode({ email, onChangeEmail }: { email: string; onChangeEmail: () => void }) {
  const { t } = useTranslation()
  const confirm = useConfirmPasswordReset()
  const request = useRequestPasswordReset()
  const cooldown = useCooldown(60)
  const { register, handleSubmit, formState } = useForm<z.input<typeof resetSchema>>({ resolver: zodResolver(resetSchema) })
  const err = (k?: string) => (k ? t(k) : undefined)

  if (confirm.isSuccess) {
    return (
      <div className="space-y-4">
        <Alert tone="success">{t('auth.resetDone')}</Alert>
        <Button asChild className="w-full"><Link to="/connexion">{t('auth.submitLogin')}</Link></Button>
      </div>
    )
  }
  return (
    <form noValidate onSubmit={handleSubmit(({ code, password }) => confirm.mutate({ email, code, password }))} className="space-y-4">
      <Alert tone="info">{t('auth.forgotCodeSent', { email })}</Alert>
      {request.isSuccess && <Alert tone="success">{t('auth.codeResent')}</Alert>}
      {confirm.isError && <Alert tone="error">{errorMessage(confirm.error, t)}</Alert>}
      <FormField label={t('auth.otpCode')} hint={t('auth.otpHint')} error={err(formState.errors.code?.message)}>
        <Input {...otpInputProps} {...register('code')} />
      </FormField>
      <FormField label={t('auth.newPassword')} hint={t('auth.passwordHint')} error={err(formState.errors.password?.message)}>
        <Input type="password" autoComplete="new-password" {...register('password')} />
      </FormField>
      <Button type="submit" className="w-full" loading={confirm.isPending}>{t('auth.resetSubmit')}</Button>
      <div className="flex flex-wrap justify-between gap-2">
        <Button type="button" variant="ghost" size="sm" disabled={cooldown.left > 0} loading={request.isPending}
          onClick={() => request.mutate(email, { onSuccess: cooldown.start })}>
          {cooldown.left > 0 ? t('auth.resendIn', { seconds: cooldown.left }) : t('auth.resendCode')}
        </Button>
        <Button type="button" variant="ghost" size="sm" onClick={onChangeEmail}>{t('auth.changeEmail')}</Button>
      </div>
    </form>
  )
}

export function ForgotPasswordPage() {
  const { t } = useTranslation()
  const options = useAuthOptions()
  if (options.isPending) return <LoadingState />
  // Réinitialisation en libre-service fermée (ou statut inconnu) : seul un administrateur réinitialise.
  if (!options.data?.selfPasswordReset) {
    return (
      <AuthCard title={t('auth.forgotTitle')} footer={<BackToLogin />}>
        <Alert tone="info">{t('auth.resetByAdmin')}</Alert>
      </AuthCard>
    )
  }
  return <SelfServiceReset />
}

function SelfServiceReset() {
  const { t } = useTranslation()
  const request = useRequestPasswordReset()
  const [email, setEmail] = useState<string | null>(null)
  const { register, handleSubmit, formState } = useForm<z.infer<typeof forgotSchema>>({ resolver: zodResolver(forgotSchema) })

  return (
    <AuthCard title={t('auth.forgotTitle')} subtitle={t('auth.forgotSubtitle')} footer={<BackToLogin />}>
      {email ? (
        <ResetWithCode email={email} onChangeEmail={() => { request.reset(); setEmail(null) }} />
      ) : (
        <form noValidate onSubmit={handleSubmit(({ email: value }) => request.mutate(value, { onSuccess: () => setEmail(value.trim().toLowerCase()) }))} className="space-y-4">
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

/** Anciens liens de réinitialisation (avant les codes OTP) : on repart de la demande de code. */
export function ResetPasswordPage() {
  return <Navigate to="/mot-de-passe-oublie" replace />
}
