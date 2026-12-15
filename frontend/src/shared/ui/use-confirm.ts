import { createContext, useContext } from 'react'

export interface ConfirmOptions {
  title?: string
  confirmLabel?: string
  danger?: boolean
}

export type Confirm = (message: string, options?: ConfirmOptions) => Promise<boolean>

export const ConfirmContext = createContext<Confirm | null>(null)

export function useConfirm(): Confirm {
  const confirm = useContext(ConfirmContext)
  return confirm ?? ((message: string) => Promise.resolve(window.confirm(message)))
}
