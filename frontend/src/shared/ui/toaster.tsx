import { CheckCircle2, X, XCircle } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'

import { cn } from '@/shared/lib/cn'

import { DURATION_MS, useToasts, type ToastItem } from './toast-store'

function Toast({ item }: { item: ToastItem }) {
  const { t } = useTranslation()
  const dismiss = useToasts((s) => s.dismiss)
  useEffect(() => {
    const id = window.setTimeout(() => dismiss(item.id), item.tone === 'error' ? DURATION_MS * 1.5 : DURATION_MS)
    return () => window.clearTimeout(id)
  }, [item.id, item.tone, dismiss])
  const Icon = item.tone === 'success' ? CheckCircle2 : XCircle
  return (
    <div className={cn('pointer-events-auto flex items-start gap-2.5 rounded-lg border border-border border-l-4 bg-surface px-3.5 py-3 text-sm text-foreground shadow-float',
      item.tone === 'success' ? 'border-l-success [&>svg]:text-success' : 'border-l-danger [&>svg]:text-danger')}>
      <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
      <span className="flex-1">{item.text}</span>
      <button type="button" className="-m-1 rounded p-1 opacity-70 hover:opacity-100" aria-label={t('common.close')} onClick={() => dismiss(item.id)}>
        <X className="size-4" aria-hidden />
      </button>
    </div>
  )
}

export function Toaster() {
  const items = useToasts((s) => s.items)
  return (
    <div aria-live="polite" role="status"
      className="pointer-events-none fixed inset-x-4 bottom-4 z-[60] flex flex-col gap-2 sm:left-auto sm:right-4 sm:w-96">
      {items.map((item) => <Toast key={item.id} item={item} />)}
    </div>
  )
}
