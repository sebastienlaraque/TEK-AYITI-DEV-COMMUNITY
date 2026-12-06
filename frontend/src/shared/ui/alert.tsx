import { AlertCircle, CheckCircle2, Info } from 'lucide-react'
import type { ReactNode } from 'react'

import { cn } from '@/shared/lib/cn'

const styles = {
  error: 'bg-danger-surface text-danger border-danger/30',
  success: 'bg-success-surface text-success border-success/30',
  info: 'bg-surface-muted text-foreground border-border',
}
const icons = { error: AlertCircle, success: CheckCircle2, info: Info }

export function Alert({ tone = 'info', children }: { tone?: keyof typeof styles; children: ReactNode }) {
  const Icon = icons[tone]
  return (
    <div role={tone === 'error' ? 'alert' : 'status'} className={cn('flex gap-2 rounded-lg border p-3 text-sm', styles[tone])}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div>{children}</div>
    </div>
  )
}
