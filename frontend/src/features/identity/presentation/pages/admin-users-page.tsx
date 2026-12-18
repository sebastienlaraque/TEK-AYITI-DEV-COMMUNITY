import { KeyRound, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'

import { errorMessage } from '@/shared/lib/error-message'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { useConfirm } from '@/shared/ui/use-confirm'
import { Card } from '@/shared/ui/card'
import { Input } from '@/shared/ui/input'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'
import { tableHeadClass } from '@/shared/ui/table'
import { pageTitleClass } from '@/shared/ui/page-header'

import { ROLES, USER_STATUSES, type Role, type UserStatus } from '../../domain/user'
import { useAdminResetPassword, useCurrentUser, useDeleteUser, useUpdateUser, useUsers } from '../hooks'

const PAGE = 20
const selectCls = 'min-h-9 rounded-lg border border-border bg-surface px-2 text-sm'

export function AdminUsersPage() {
  const { t } = useTranslation()
  const [search, setSearch] = useState('')
  const [role, setRole] = useState<Role | ''>('')
  const [offset, setOffset] = useState(0)
  const me = useCurrentUser().data
  const users = useUsers({ search, role: role || undefined, offset, limit: PAGE })
  const update = useUpdateUser()
  const remove = useDeleteUser()
  const confirm = useConfirm()
  const reset = useAdminResetPassword()
  // Mot de passe provisoire : affiché une seule fois, jamais conservé ailleurs que dans cet écran.
  const [temp, setTemp] = useState<{ name: string; email: string; password: string } | null>(null)
  const [copied, setCopied] = useState(false)
  const onReset = (u: { id: string; fullName: string; email: string }) =>
    void confirm(t('users.resetConfirm', { name: u.fullName }), { confirmLabel: t('users.resetPassword') }).then((ok) => {
      if (!ok) return
      setTemp(null)
      setCopied(false)
      reset.mutate(u.id, { onSuccess: (password) => setTemp({ name: u.fullName, email: u.email, password }) })
    })
  const copy = () => {
    if (!temp) return
    void navigator.clipboard?.writeText(temp.password).then(() => setCopied(true), () => setCopied(false))
  }
  const onDelete = (id: string, name: string) =>
    void confirm(t('users.deleteConfirm', { name }), { confirmLabel: t('users.delete') }).then((ok) => ok && remove.mutate(id))

  return (
    <div className="space-y-6">
      <h1 className={pageTitleClass}>{t('users.title')}</h1>
      <div className="flex flex-col gap-3 sm:flex-row">
        <Input
          type="search"
          aria-label={t('users.search')}
          placeholder={t('users.search')}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setOffset(0)
          }}
        />
        <select
          aria-label={t('users.role')}
          className={`${selectCls} min-h-11 sm:w-56`}
          value={role}
          onChange={(e) => {
            setRole(e.target.value as Role | '')
            setOffset(0)
          }}
        >
          <option value="">{t('users.allRoles')}</option>
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {t(`roles.${r}`)}
            </option>
          ))}
        </select>
      </div>
      {update.isError && <Alert tone="error">{errorMessage(update.error, t)}</Alert>}
      {remove.isError && <Alert tone="error">{errorMessage(remove.error, t)}</Alert>}
      {reset.isError && <Alert tone="error">{errorMessage(reset.error, t)}</Alert>}
      {temp && (
        <Card role="status" className="space-y-3 border-accent">
          <p className="text-sm font-semibold">{t('users.tempPasswordTitle', { name: temp.name, email: temp.email })}</p>
          <div className="flex flex-wrap items-center gap-2">
            <code className="select-all rounded-lg bg-surface-muted px-3 py-2 font-mono text-base tracking-wide">{temp.password}</code>
            <Button variant="outline" size="sm" onClick={copy}>{copied ? t('users.copied') : t('users.copy')}</Button>
          </div>
          <p className="text-xs text-muted-foreground">{t('users.tempPasswordHint')}</p>
          <Button size="sm" onClick={() => setTemp(null)}>{t('users.tempPasswordDone')}</Button>
        </Card>
      )}
      {remove.isSuccess && <Alert tone="success">{t('users.deleted')}</Alert>}
      {update.isSuccess && <Alert tone="success">{t('users.updated')}</Alert>}
      {users.isPending ? (
        <LoadingState />
      ) : users.isError ? (
        <ErrorState message={errorMessage(users.error, t)} onRetry={() => void users.refetch()} />
      ) : users.data.results.length === 0 ? (
        <EmptyState title={t('users.empty')} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[640px] text-left text-sm">
            <caption className="sr-only">{t('users.title')}</caption>
            <thead className={tableHeadClass}>
              <tr>
                <th scope="col" className="px-4 py-3">{t('users.name')}</th>
                <th scope="col" className="px-4 py-3">{t('users.role')}</th>
                <th scope="col" className="px-4 py-3">{t('users.status')}</th>
                <th scope="col" className="px-4 py-3"><span className="sr-only">{t('users.actions')}</span></th>
              </tr>
            </thead>
            <tbody>
              {users.data.results.map((u) => (
                <tr key={u.id} className="border-b border-border last:border-0">
                  <td className="px-4 py-3">
                    <div className="font-semibold">{u.fullName}</div>
                    <div className="text-xs text-muted-foreground">{u.email}</div>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      aria-label={`${t('users.role')} — ${u.fullName}`}
                      className={selectCls}
                      value={u.role}
                      disabled={update.isPending}
                      onChange={(e) => update.mutate({ userId: u.id, role: e.target.value as Role })}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {t(`roles.${r}`)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <select
                      aria-label={`${t('users.status')} — ${u.fullName}`}
                      className={selectCls}
                      value={u.status}
                      disabled={update.isPending || u.id === me?.id}
                      onChange={(e) => update.mutate({ userId: u.id, status: e.target.value as UserStatus })}
                    >
                      {USER_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {t(`statuses.${s}`)}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    {u.id !== me?.id && u.status !== 'disabled' && (
                      <Button variant="ghost" size="icon" aria-label={t('users.resetPasswordNamed', { name: u.fullName })}
                        title={t('users.resetPassword')}
                        loading={reset.isPending && reset.variables === u.id} onClick={() => onReset(u)}>
                        <KeyRound className="size-4" aria-hidden />
                      </Button>
                    )}
                    {u.id !== me?.id && (
                      <Button variant="ghost" size="icon" aria-label={t('users.deleteNamed', { name: u.fullName })}
                        loading={remove.isPending && remove.variables === u.id} onClick={() => onDelete(u.id, u.fullName)}>
                        <Trash2 className="size-4 text-danger" aria-hidden />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {users.data && (
        <div className="flex items-center justify-between text-sm">
          <span className="text-muted-foreground">{t('users.total', { count: users.data.count })}</span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              {t('users.previous')}
            </Button>
            <Button variant="outline" size="sm" disabled={offset + PAGE >= users.data.count} onClick={() => setOffset(offset + PAGE)}>
              {t('users.next')}
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
