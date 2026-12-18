import { Bell } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'

import { cn } from '@/shared/lib/cn'
import { formatDate } from '@/shared/lib/format'
import { Button } from '@/shared/ui/button'

import type { AppNotification } from '../domain/notification'
import { useMarkNotificationsRead, useNotifications } from './hooks'

/** Cloche de la barre du haut : nombre de non lues et panneau des dernières notifications. */
export function NotificationBell({ className }: { className?: string }) {
  const { t, i18n } = useTranslation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const inbox = useNotifications(true)
  const mark = useMarkNotificationsRead()
  const unread = inbox.data?.unread ?? 0

  useEffect(() => {
    if (!open) return undefined
    const onDown = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false) }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  const onPick = (n: AppNotification) => {
    if (!n.read) mark.mutate(n.id)
    setOpen(false)
    if (n.link) navigate(n.link)
  }

  return (
    <div ref={box} className={cn('relative', className)}>
      <Button variant="onDark" size="icon" className="relative border-transparent" aria-expanded={open} aria-haspopup="true"
        aria-label={unread ? `${t('notifications.open')} — ${t('notifications.unread', { count: unread })}` : t('notifications.open')}
        onClick={() => setOpen((o) => !o)}>
        <Bell className="size-5" aria-hidden />
        {unread > 0 && (
          <span aria-hidden className="absolute -right-0.5 -top-0.5 inline-grid h-5 min-w-5 place-items-center rounded-full bg-sun px-1 text-[0.7rem] font-bold leading-none text-brand-navy">
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </Button>
      {open && (
        <div role="dialog" aria-label={t('notifications.title')}
          className="fixed inset-x-2 top-16 z-50 max-h-[70vh] overflow-y-auto rounded-card border border-border bg-surface text-foreground shadow-card sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-96">
          <div className="sticky top-0 flex items-center justify-between gap-2 border-b border-border bg-surface px-4 py-3">
            <h2 className="text-sm font-bold">{t('notifications.title')}</h2>
            {unread > 0 && (
              <button type="button" className="text-xs font-semibold text-accent hover:underline" onClick={() => mark.mutate(undefined)}>
                {t('notifications.markAll')}
              </button>
            )}
          </div>
          {inbox.isError ? (
            <p className="px-4 py-6 text-center text-sm text-muted-foreground">{t('notifications.error')}</p>
          ) : !inbox.data?.items.length ? (
            <p className="px-4 py-6 text-center text-sm text-muted-foreground">{t('notifications.empty')}</p>
          ) : (
            <ul>
              {inbox.data.items.map((n) => (
                <li key={n.id} className="border-b border-border last:border-0">
                  <button type="button" onClick={() => onPick(n)}
                    className={cn('flex w-full gap-2.5 px-4 py-3 text-left hover:bg-surface-muted', !n.read && 'bg-accent/5')}>
                    <span aria-hidden className={cn('mt-1.5 size-2 shrink-0 rounded-full', n.read ? 'bg-transparent' : 'bg-accent')} />
                    <span className="min-w-0 flex-1">
                      <span className={cn('block text-sm', !n.read && 'font-semibold')}>{n.title}</span>
                      {n.body && <span className="line-clamp-2 block text-xs text-muted-foreground">{n.body}</span>}
                      <span className="mt-0.5 block text-[0.7rem] text-muted-foreground">{formatDate(n.createdAt, i18n.language, true)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
