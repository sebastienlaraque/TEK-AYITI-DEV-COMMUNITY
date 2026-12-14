import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { FormField } from '@/shared/ui/form-field'
import { Input } from '@/shared/ui/input'

import { AuthCard } from '../auth-card'
import { useRegister } from '../hooks'
import { registerSchema, type RegisterValues } from '../schemas'
import { applyServerErrors } from '../server-errors'

export function RegisterPage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const signup = useRegister()
  const { register, handleSubmit, formState, setError } = useForm<RegisterValues>({ resolver: zodResolver(registerSchema) })
  const err = (k?: string) => (k ? (k.startsWith('validation.') ? t(k) : k) : undefined)

  const onSubmit = handleSubmit((values) =>
    signup.mutate(values, {
      // Le compte n'existe vraiment qu'une fois l'adresse confirmée par le code reçu par e-mail.
      onSuccess: ({ email, codeSent }) => navigate(`/verifier-email?email=${encodeURIComponent(email)}`, { state: { codeSent } }),
      onError: (e) => applyServerErrors(e, setError, { email: 'email', full_name: 'fullName', password: 'password' }),
    }),
  )

  return (
    <AuthCard
      title={t('auth.registerTitle')}
      subtitle={t('auth.registerSubtitle')}
      footer={
        <>
          {t('auth.hasAccount')}{' '}
          <Link className="font-semibold text-accent underline-offset-4 hover:underline" to="/connexion">
            {t('nav.login')}
          </Link>
        </>
      }
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4">
        {signup.isError && <Alert tone="error">{errorMessage(signup.error, t)}</Alert>}
        <FormField label={t('auth.fullName')} error={err(formState.errors.fullName?.message)}>
          <Input autoComplete="name" {...register('fullName')} />
        </FormField>
        <FormField label={t('auth.email')} error={err(formState.errors.email?.message)}>
          <Input type="email" autoComplete="email" {...register('email')} />
        </FormField>
        <FormField label={t('auth.password')} hint={t('auth.passwordHint')} error={err(formState.errors.password?.message)}>
          <Input type="password" autoComplete="new-password" {...register('password')} />
        </FormField>
        <Button type="submit" className="w-full" loading={signup.isPending}>
          {t('auth.submitRegister')}
        </Button>
      </form>
    </AuthCard>
  )
}
