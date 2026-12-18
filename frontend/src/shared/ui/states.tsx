import { Inbox } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { Alert } from './alert'
import { Button } from './button'

export function LoadingState({ label }: { label?: string }) {
  const { t } = useTranslation()
  return (
    <div role="status" className="flex items-center justify-center gap-2.5 py-12 text-muted-foreground">
      <span aria-hidden className="size-2.5 animate-[tek-pulse_1s_infinite] rounded-full bg-primary" />
      <span>{label ?? t('common.loading')}</span>
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <div className="space-y-3 py-6">
      <Alert tone="error">{message}</Alert>
      {onRetry && (
        <Button variant="outline" onClick={onRetry}>
          {t('common.retry')}
        </Button>
      )}
    </div>
  )
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-card border border-dashed border-input px-5 py-10 text-center">
      <span className="grid size-11 place-items-center rounded-full bg-surface-muted"><Inbox className="size-5 text-muted-foreground" aria-hidden /></span>
      <p className="font-display text-lg font-semibold text-heading">{title}</p>
      {children && <div className="text-sm text-muted-foreground">{children}</div>}
    </div>
  )
}
