import { zodResolver } from '@hookform/resolvers/zod'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import type { z } from 'zod'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { FormField } from '@/shared/ui/form-field'
import { Input } from '@/shared/ui/input'

import { AuthCard } from '../auth-card'
import { useResendVerification, useVerifyEmail } from '../hooks'
import { verifySchema } from '../schemas'

/** Délai avant de pouvoir redemander un code (le serveur ignore les demandes plus rapprochées). */
export const RESEND_DELAY_SECONDS = 60

/** Compte à rebours en secondes ; `start()` le relance. */
export function useCooldown(initial: number) {
  const [left, setLeft] = useState(initial)
  useEffect(() => {
    if (left <= 0) return undefined
    const id = window.setTimeout(() => setLeft((s) => s - 1), 1000)
    return () => window.clearTimeout(id)
  }, [left])
  return { left, start: () => setLeft(RESEND_DELAY_SECONDS) }
}

/** Champ du code à 6 chiffres : clavier numérique sur mobile et remplissage automatique depuis l'e-mail/SMS. */
export const otpInputProps = {
  inputMode: 'numeric' as const, autoComplete: 'one-time-code', maxLength: 9, placeholder: '123456',
  className: 'text-center font-mono text-lg tracking-[0.4em]',
}

export function VerifyEmailPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  // L'adresse passe par l'état de navigation, jamais par l'URL : une URL finit dans l'historique et les journaux.
  const state = useLocation().state as { email?: string; codeSent?: boolean } | null
  const codeSent = state?.codeSent
  const verify = useVerifyEmail()
  const resend = useResendVerification()
  const cooldown = useCooldown(codeSent === false ? 0 : RESEND_DELAY_SECONDS)
  const { register, handleSubmit, formState, getValues, trigger } = useForm<z.input<typeof verifySchema>>({
    resolver: zodResolver(verifySchema), defaultValues: { email: state?.email ?? params.get('email') ?? '', code: '' },
  })
  const err = (k?: string) => (k ? t(k) : undefined)

  const onSubmit = handleSubmit(({ email, code }) =>
    verify.mutate({ email, code }, { onSuccess: (user) => { if (user.status === 'active') navigate('/tableau-de-bord', { replace: true }) } }),
  )
  const onResend = async () => {
    if (!(await trigger('email'))) return
    resend.mutate(getValues('email'), { onSuccess: cooldown.start })
  }

  return (
    <AuthCard
      title={t('auth.verifyTitle')}
      subtitle={t('auth.verifySubtitle')}
      footer={<Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/connexion">{t('auth.backToLogin')}</Link>}
    >
      {verify.data?.status === 'pending' ? (
        <Alert tone="success">{t('auth.verifiedPending')}</Alert>
      ) : (
        <form noValidate onSubmit={onSubmit} className="space-y-4">
          {codeSent === false && !resend.isSuccess && <Alert tone="error">{t('auth.codeNotSent')}</Alert>}
          {resend.isSuccess && <Alert tone="success">{t('auth.codeResent')}</Alert>}
          {verify.isError && <Alert tone="error">{errorMessage(verify.error, t)}</Alert>}
          {resend.isError && <Alert tone="error">{errorMessage(resend.error, t)}</Alert>}
          <FormField label={t('auth.email')} error={err(formState.errors.email?.message)}>
            <Input type="email" autoComplete="email" {...register('email')} />
          </FormField>
          <FormField label={t('auth.otpCode')} hint={t('auth.otpHint')} error={err(formState.errors.code?.message)}>
            <Input {...otpInputProps} {...register('code')} />
          </FormField>
          <Button type="submit" className="w-full" loading={verify.isPending}>{t('auth.verifySubmit')}</Button>
          <Button type="button" variant="ghost" className="w-full" disabled={cooldown.left > 0} loading={resend.isPending} onClick={() => void onResend()}>
            {cooldown.left > 0 ? t('auth.resendIn', { seconds: cooldown.left }) : t('auth.resendCode')}
          </Button>
        </form>
      )}
    </AuthCard>
  )
}
