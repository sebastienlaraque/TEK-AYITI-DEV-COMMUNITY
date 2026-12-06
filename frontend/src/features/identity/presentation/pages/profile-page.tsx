import { zodResolver } from '@hookform/resolvers/zod'
import { Camera } from 'lucide-react'
import { useState, type ChangeEvent } from 'react'
import { useForm } from 'react-hook-form'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import type { z } from 'zod'

import { useUiStore } from '@/shared/stores/ui-store'
import { errorMessage } from '@/shared/lib/error-message'
import { LANGUAGES } from '@/shared/i18n'
import { Alert } from '@/shared/ui/alert'
import { Avatar } from '@/shared/ui/avatar'
import { Button } from '@/shared/ui/button'
import { Card, CardTitle } from '@/shared/ui/card'
import { FormField } from '@/shared/ui/form-field'
import { Input, Textarea } from '@/shared/ui/input'
import { LoadingState } from '@/shared/ui/states'

import type { User } from '../../domain/user'
import { useAvatar, useChangePassword, useCurrentUser, useUpdateProfile } from '../hooks'
import { changePasswordSchema, profileSchema, type ProfileValues } from '../schemas'
import { applyServerErrors } from '../server-errors'

const tr = (t: (k: string) => string, k?: string) => (k ? (k.startsWith('validation.') ? t(k) : k) : undefined)

function ProfileForm({ user }: { user: User }) {
  const { t } = useTranslation()
  const setLanguage = useUiStore((s) => s.setLanguage)
  const update = useUpdateProfile()
  const { register, handleSubmit, formState, setError, reset } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: { fullName: user.fullName, bio: user.bio, preferredLanguage: user.preferredLanguage, groupName: user.groupName },
  })
  const onSubmit = handleSubmit((values) =>
    update.mutate(values, {
      onSuccess: (u) => {
        reset({ fullName: u.fullName, bio: u.bio, preferredLanguage: u.preferredLanguage, groupName: u.groupName })
        setLanguage(u.preferredLanguage)
      },
      onError: (e) => applyServerErrors(e, setError, { full_name: 'fullName', bio: 'bio', preferred_language: 'preferredLanguage', group_name: 'groupName' }),
    }),
  )
  return (
    <form noValidate onSubmit={onSubmit} className="space-y-4">
      {update.isSuccess && !formState.isDirty && <Alert tone="success">{t('common.saved')}</Alert>}
      {update.isError && <Alert tone="error">{errorMessage(update.error, t)}</Alert>}
      <FormField label={t('auth.fullName')} error={tr(t, formState.errors.fullName?.message)}>
        <Input autoComplete="name" {...register('fullName')} />
      </FormField>
      <FormField label={t('profile.group')} hint={t('profile.groupHint')} error={tr(t, formState.errors.groupName?.message)}>
        <Input maxLength={100} {...register('groupName')} />
      </FormField>
      <FormField label={t('profile.bio')} error={tr(t, formState.errors.bio?.message)}>
        <Textarea rows={4} {...register('bio')} />
      </FormField>
      <FormField label={t('profile.language')}>
        <select className="min-h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm" {...register('preferredLanguage')}>
          {LANGUAGES.map((l) => (
            <option key={l.code} value={l.code}>
              {l.label}
            </option>
          ))}
        </select>
      </FormField>
      <Button type="submit" loading={update.isPending} disabled={!formState.isDirty}>
        {t('common.save')}
      </Button>
    </form>
  )
}

function PasswordForm() {
  const { t } = useTranslation()
  const change = useChangePassword()
  const { register, handleSubmit, formState, setError, reset } = useForm<z.infer<typeof changePasswordSchema>>({
    resolver: zodResolver(changePasswordSchema),
  })
  const onSubmit = handleSubmit((v) =>
    change.mutate(v, {
      onSuccess: () => reset({ current: '', next: '' }),
      onError: (e) => applyServerErrors(e, setError, { password: 'next' }),
    }),
  )
  return (
    <form noValidate onSubmit={onSubmit} className="space-y-4">
      {change.isSuccess && <Alert tone="success">{t('auth.passwordChanged')}</Alert>}
      {change.isError && <Alert tone="error">{errorMessage(change.error, t)}</Alert>}
      <FormField label={t('auth.currentPassword')} error={tr(t, formState.errors.current?.message)}>
        <Input type="password" autoComplete="current-password" {...register('current')} />
      </FormField>
      <FormField label={t('auth.newPassword')} hint={t('auth.passwordHint')} error={tr(t, formState.errors.next?.message)}>
        <Input type="password" autoComplete="new-password" {...register('next')} />
      </FormField>
      <Button type="submit" variant="outline" loading={change.isPending}>
        {t('auth.changePassword')}
      </Button>
    </form>
  )
}

function AvatarForm({ user }: { user: User }) {
  const { t } = useTranslation()
  const { upload, remove } = useAvatar()
  const [error, setError] = useState<string | null>(null)
  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null)
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    if (!/^image\/(png|jpeg|webp|gif)$/.test(file.type)) return setError(t('profile.avatarFormat'))
    if (file.size > 2 * 1024 * 1024) return setError(t('profile.avatarTooBig'))
    const reader = new FileReader()
    reader.onload = () => upload.mutate(String(reader.result))
    reader.readAsDataURL(file)
  }
  const failure = error ?? (upload.isError ? errorMessage(upload.error, t) : remove.isError ? errorMessage(remove.error, t) : null)
  return (
    <div className="flex flex-wrap items-center gap-4">
      <Avatar userId={user.id} name={user.fullName} version={user.avatarVersion} size="xl" />
      <div className="space-y-2">
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <label className="cursor-pointer">
              <Camera className="size-4" aria-hidden />{upload.isPending ? t('common.loading') : t('profile.changeAvatar')}
              <input type="file" accept="image/png,image/jpeg,image/webp,image/gif" className="sr-only" onChange={onFile} />
            </label>
          </Button>
          {user.avatarVersion > 0 && <Button variant="ghost" size="sm" onClick={() => remove.mutate()}>{t('profile.removeAvatar')}</Button>}
        </div>
        <p className="text-xs text-muted-foreground">{t('profile.avatarHint')}</p>
        {failure && <Alert tone="error">{failure}</Alert>}
      </div>
    </div>
  )
}

export function ProfilePage() {
  const { t, i18n } = useTranslation()
  const { data: user } = useCurrentUser()
  if (!user) return <LoadingState />
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <Avatar userId={user.id} name={user.fullName} version={user.avatarVersion} size="lg" />
        <div>
          <h1 className="text-2xl font-extrabold">{t('profile.title')}</h1>
          <p className="text-sm text-muted-foreground">
            {user.email} · {t(`roles.${user.role}`)}
            {user.createdAt && <> · {t('profile.memberSince', { date: user.createdAt.toLocaleDateString(i18n.language) })}</>}
          </p>
        </div>
      </header>
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle>{t('profile.photo')}</CardTitle>
          <Link to={`/membres/${user.id}`} className="text-sm font-semibold text-accent">{t('profile.seePublic')}</Link>
        </div>
        <AvatarForm user={user} />
      </Card>
      <Card className="space-y-4">
        <CardTitle>{t('profile.title')}</CardTitle>
        <ProfileForm user={user} />
      </Card>
      <Card className="space-y-4">
        <CardTitle>{t('auth.changePassword')}</CardTitle>
        <PasswordForm />
      </Card>
    </div>
  )
}
