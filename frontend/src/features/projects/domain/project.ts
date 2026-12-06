import type { Author } from '@/features/community/domain/community'

export interface ProjectSummary {
  id: string
  title: string
  summary: string
  tech: string[]
  status: 'draft' | 'published'
  hidden: boolean
  owner: Author
  starCount: number
  feedbackCount: number
  starred: boolean
  updatedAt: string
  canEdit: boolean
  canModerate: boolean
  repoUrl: string
  demoUrl: string
}

export interface Feedback {
  id: string
  author: Author
  body: string
  createdAt: string
  canDelete: boolean
}

export interface Project extends ProjectSummary {
  description: string
  createdAt: string
  feedback: Feedback[]
}

export interface ProjectInput {
  title: string
  summary: string
  description: string
  repoUrl: string
  demoUrl: string
  tech: string[]
}

/** Lien affichable : http(s) uniquement (le serveur refuse déjà tout autre schéma). */
export function safeUrl(url: string): string | null {
  try {
    const u = new URL(url)
    return u.protocol === 'https:' || u.protocol === 'http:' ? u.toString() : null
  } catch {
    return null
  }
}
