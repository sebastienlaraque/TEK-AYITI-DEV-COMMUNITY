import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { ApiError } from '@/shared/lib/http'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { FormField } from '@/shared/ui/form-field'
import { Input } from '@/shared/ui/input'

import { AuthCard } from '../auth-card'
import { useLogin } from '../hooks'
import { loginSchema, type LoginValues } from '../schemas'

export function LoginPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/tableau-de-bord'
  const login = useLogin()
  const { register, handleSubmit, formState } = useForm<LoginValues>({ resolver: zodResolver(loginSchema) })
  const err = (k?: string) => (k ? t(k) : undefined)

  const onSubmit = handleSubmit((values) => login.mutate(values, {
    onSuccess: () => navigate(from, { replace: true }),
    // Adresse jamais confirmée : un nouveau code vient d'être envoyé, on passe à sa saisie.
    onError: (e) => {
      if (e instanceof ApiError && e.code === 'email_not_verified') {
        navigate(`/verifier-email?email=${encodeURIComponent(values.email.trim().toLowerCase())}`)
      }
    },
  }))

  return (
    <AuthCard
      title={t('auth.loginTitle')}
      subtitle={t('auth.loginSubtitle')}
      footer={
        <>
          {t('auth.noAccount')}{' '}
          <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/inscription">
            {t('nav.register')}
          </Link>
        </>
      }
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4">
        {login.isError && <Alert tone="error">{errorMessage(login.error, t)}</Alert>}
        <FormField label={t('auth.email')} error={err(formState.errors.email?.message)}>
          <Input type="email" autoComplete="email" {...register('email')} />
        </FormField>
        <FormField label={t('auth.password')} error={err(formState.errors.password?.message)}>
          <Input type="password" autoComplete="current-password" {...register('password')} />
        </FormField>
        <div className="text-right text-sm">
          <Link className="font-medium text-accent underline-offset-4 hover:underline" to="/mot-de-passe-oublie">
            {t('auth.forgot')}
          </Link>
        </div>
        <Button type="submit" className="w-full" loading={login.isPending}>
          {t('auth.submitLogin')}
        </Button>
      </form>
    </AuthCard>
  )
}
