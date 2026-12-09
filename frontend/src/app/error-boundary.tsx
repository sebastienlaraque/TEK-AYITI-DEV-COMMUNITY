import { Component, type ErrorInfo, type ReactNode } from 'react'

interface State {
  error: Error | null
}

/**
 * Barrière d'erreur globale : un plantage de rendu (ex. réponse API inattendue) affiche un écran propre
 * et un bouton « Recharger » au lieu d'une page blanche ou d'un message technique brut.
 * Volontairement sans dépendance (i18n, routeur) pour fonctionner même si un fournisseur échoue.
 */
export class ErrorBoundary extends Component<{ children: ReactNode }, State> {
  override state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    // Trace minimale en console pour le diagnostic ; aucune donnée personnelle envoyée à un tiers.
    console.error('Erreur non rattrapée :', error, info.componentStack)
  }

  override render(): ReactNode {
    if (!this.state.error) return this.props.children
    return (
      <div className="grid min-h-dvh place-items-center bg-background p-6 text-center text-foreground">
        <div className="max-w-md space-y-4">
          <h1 className="text-2xl font-extrabold text-heading">Une erreur est survenue</h1>
          <p className="text-muted-foreground">
            L’application a rencontré un problème inattendu. Rechargez la page ; si le problème persiste, réessayez plus tard.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="min-h-11 rounded-[10px] border border-primary bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground hover:bg-primary-hover"
          >
            Recharger la page
          </button>
        </div>
      </div>
    )
  }
}
