import { AlertTriangle } from 'lucide-react'
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'

import { Button } from './button'

interface ConfirmOptions {
  title?: string
  confirmLabel?: string
  danger?: boolean
}

type Confirm = (message: string, options?: ConfirmOptions) => Promise<boolean>

const ConfirmContext = createContext<Confirm | null>(null)

/** Boîte de confirmation accessible (focus piégé sur les boutons, Échap = annuler) pour les actions sensibles. */
export function ConfirmProvider({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const [state, setState] = useState<{ message: string; options: ConfirmOptions; resolve: (ok: boolean) => void } | null>(null)
  const cancelRef = useRef<HTMLButtonElement>(null)
  const confirm = useCallback<Confirm>((message, options = {}) => new Promise((resolve) => setState({ message, options, resolve })), [])
  const close = (ok: boolean) => {
    state?.resolve(ok)
    setState(null)
  }
  useEffect(() => {
    if (state) cancelRef.current?.focus()
  }, [state])
  return (
    <ConfirmContext.Provider value={confirm}>
      {children}
      {state && (
        <div className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-brand-navy/55 px-3 py-[5vh]" onKeyDown={(e) => e.key === 'Escape' && close(false)}>
          <div role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-message"
            className="w-full max-w-[520px] space-y-4 rounded-card bg-surface p-5 shadow-[0_20px_60px_rgba(0,0,0,.3)]">
            <div className="flex items-start gap-3">
              {state.options.danger !== false && <AlertTriangle className="mt-0.5 size-5 shrink-0 text-danger" aria-hidden />}
              <div className="space-y-1">
                <h2 id="confirm-title" className="font-bold">{state.options.title ?? t('confirm.title')}</h2>
                <p id="confirm-message" className="text-sm text-muted-foreground">{state.message}</p>
              </div>
            </div>
            <div className="flex justify-end gap-2">
              <Button ref={cancelRef} variant="outline" onClick={() => close(false)}>{t('common.cancel')}</Button>
              <Button variant={state.options.danger === false ? 'primary' : 'danger'} onClick={() => close(true)}>
                {state.options.confirmLabel ?? t('confirm.ok')}
              </Button>
            </div>
          </div>
        </div>
      )}
    </ConfirmContext.Provider>
  )
}

export function useConfirm(): Confirm {
  const confirm = useContext(ConfirmContext)
  return confirm ?? ((message: string) => Promise.resolve(window.confirm(message)))
}
