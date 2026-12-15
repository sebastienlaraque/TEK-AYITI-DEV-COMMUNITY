import { create } from 'zustand'

export type Tone = 'success' | 'error'
export interface ToastItem {
  id: number
  tone: Tone
  text: string
}

const MAX_VISIBLE = 3
export const DURATION_MS = 4000
let nextId = 1

/** État d'interface uniquement : la file des bulles affichées. */
export const useToasts = create<{ items: ToastItem[]; push: (tone: Tone, text: string) => void; dismiss: (id: number) => void }>((set) => ({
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
