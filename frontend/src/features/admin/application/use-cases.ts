import type { ImportChoice } from '../domain/admin'
import type { AdminRepository, ImportSource } from './ports'

export function makeAdminUseCases(repo: AdminRepository) {
  return {
    dashboard: () => repo.dashboard(),
    reports: (status: string) => repo.reports(status),
    resolve: (id: string, decision: 'hide' | 'dismiss', note = '') => repo.resolve(id, decision, note.trim()),
    audit: (action: string, offset: number) => repo.audit(action.trim(), offset),
    settings: () => repo.settings(),
    saveSettings: (value: { requireRegistrationApproval: boolean }) => repo.saveSettings(value),
    preview: (source: ImportSource) => repo.preview(source),
    apply: (source: ImportSource, choices: Record<string, ImportChoice>, parentFolderId: string | null, publish: boolean) =>
      repo.apply(source, choices, parentFolderId, publish),
    generate: (content: string, path: string, hidden: boolean) => repo.generate(content, path, hidden),
    /** Appel explicite uniquement (bouton) : le serveur met le résultat en cache par contenu d'exercice. */
    metadata: (source: ImportSource, exercisePath = '', force = false) => repo.metadata(source, exercisePath, force),
  }
}

export type AdminUseCases = ReturnType<typeof makeAdminUseCases>
