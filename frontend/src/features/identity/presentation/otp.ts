import { useEffect, useState } from 'react'

/** Délai avant de pouvoir redemander un code (le serveur ignore les demandes plus rapprochées). */
export const RESEND_DELAY_SECONDS = 60

/** Compte à rebours en secondes ; `start()` le relance. */
export function useCooldown(initial: number) {
  const [left, setLeft] = useState(initial)
  useEffect(() => {
    if (left <= 0) return undefined
    const id = window.setTimeout(() => setLeft((s) => s - 1), 1000)
    return () => window.clearTimeout(id)
  }, [left])
  return { left, start: () => setLeft(RESEND_DELAY_SECONDS) }
}

/** Champ du code à 6 chiffres : clavier numérique sur mobile et remplissage automatique depuis l'e-mail/SMS. */
export const otpInputProps = {
  inputMode: 'numeric' as const, autoComplete: 'one-time-code', maxLength: 9, placeholder: '123456',
  className: 'text-center font-mono text-lg tracking-[0.4em]',
}
