import { CheckCircle2, X, XCircle } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { create } from 'zustand'

import { cn } from '@/shared/lib/cn'

type Tone = 'success' | 'error'
interface ToastItem {
  id: number
  tone: Tone
  text: string
}

const MAX_VISIBLE = 3
const DURATION_MS = 4000
let nextId = 1

/** État d'interface uniquement : la file des bulles affichées. */
const useToasts = create<{ items: ToastItem[]; push: (tone: Tone, text: string) => void; dismiss: (id: number) => void }>((set) => ({
  items: [],
  push: (tone, text) =>
    set((s) => ({ items: [...s.items.filter((t) => t.text !== text), { id: nextId++, tone, text }].slice(-MAX_VISIBLE) })),
  dismiss: (id) => set((s) => ({ items: s.items.filter((t) => t.id !== id) })),
}))

/** Bulle de confirmation (ou d'erreur) affichée quelques secondes en bas de l'écran. */
export const toast = {
  success: (text: string) => useToasts.getState().push('success', text),
  error: (text: string) => useToasts.getState().push('error', text),
}

function Toast({ item }: { item: ToastItem }) {
  const { t } = useTranslation()
  const dismiss = useToasts((s) => s.dismiss)
  useEffect(() => {
    const id = window.setTimeout(() => dismiss(item.id), item.tone === 'error' ? DURATION_MS * 1.5 : DURATION_MS)
    return () => window.clearTimeout(id)
  }, [item.id, item.tone, dismiss])
  const Icon = item.tone === 'success' ? CheckCircle2 : XCircle
  return (
    <div className={cn('pointer-events-auto flex items-start gap-2 rounded-[10px] border px-3.5 py-3 text-sm shadow-card',
      item.tone === 'success' ? 'border-emerald-300 bg-emerald-50 text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950 dark:text-emerald-100'
        : 'border-red-300 bg-red-50 text-red-900 dark:border-red-800 dark:bg-red-950 dark:text-red-100')}>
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
