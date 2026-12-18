import { AlertCircle, AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/cn'

/** Bandeau à filet gauche coloré : le ton se lit sans dépendre du seul fond. */
const styles = {
  error: 'border-l-danger bg-danger-surface text-danger',
  success: 'border-l-success bg-success-surface text-success',
  warning: 'border-l-warning bg-warning-surface text-warning',
  info: 'border-l-primary bg-accent-surface text-accent',
}
const icons = { error: AlertCircle, success: CheckCircle2, warning: AlertTriangle, info: Info }

export function Alert({ tone = 'info', children }: { tone?: keyof typeof styles; children: ReactNode }) {
  const Icon = icons[tone]
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cn('flex gap-2.5 rounded-lg border-l-4 px-3.5 py-3 text-sm [&_a]:font-semibold [&_a]:underline', styles[tone])}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="text-foreground">{children}</div>
    </div>
  )
}
