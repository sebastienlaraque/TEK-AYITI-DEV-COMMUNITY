export interface Dashboard {
  usersByRole: Record<string, number>
  usersByStatus: Record<string, number>
  exercisesByStatus: Record<string, number>
  submissionsTotal: number
  submissions7d: number
  averageScore7d: number | null
  activeToday: number
  onlineNow: number
  topics: number
  projectsPublished: number
  openReports: number
  dailySubmissions: { day: string; count: number }[]
  /** /django-admin/ exposé par le serveur (fermé en production). */
  djangoAdmin?: boolean
}

export interface ReportItem {
  id: string
  targetType: 'topic' | 'reply' | 'project' | 'feedback'
  targetId: string
  reason: string
  status: 'open' | 'resolved' | 'dismissed'
  createdAt: string
  resolvedAt: string | null
  note: string
  content: { excerpt: string; author: string; link: string; hidden: boolean } | null
}

export interface AuditEntry {
  createdAt: string
  actorEmail: string
  action: string
  targetType: string
  targetId: string
  detail: string
}

export interface ImportFile {
  path: string
  content: string
}

export interface PlannedExercise {
  key: string
  path: string
  folderPath: string[]
  title: string
  shortDescription: string
  instructions: string
  difficulty: 'easy' | 'medium' | 'hard'
  maxAttempts: number
  studentFilename: string
  starterCode: string
  starterSource: string | null
  hasSolution: boolean
  generated: boolean
  tests: { path: string; name: string; visibility: 'public' | 'hidden'; weight: number; format: string | null; testCount: number }[]
  warnings: string[]
}

export interface ImportPreview {
  exercises: PlannedExercise[]
  folders: string[]
  warnings: string[]
  filesRead: number
}

export interface ImportChoice {
  include: boolean
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  maxAttempts: number
  /** Renseignés après « Fiche IA » puis relus par le professeur. */
  description?: string
  instructions?: string
  hints?: string[]
}

export interface ExerciseMetadata {
  title: string
  description: string
  instructions: string[]
  difficulty: 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED'
  hints: string[]
  missing: string[]
  /** Calculées localement à partir des tests visibles (jamais des tests cachés, jamais par l'IA). */
  expectedOutputs?: string[]
}

export interface MetadataResult {
  metadata: ExerciseMetadata
  appDifficulty: 'easy' | 'medium' | 'hard'
  /** ai : nouvelle génération ; cache : déjà générée (aucun coût) ; rules : déduite des tests sans IA */
  source: 'ai' | 'cache' | 'rules'
  warnings: string[]
  filesUsed: string[]
}

export const numbered = (lines: string[]) => lines.map((l, i) => `${i + 1}. ${l}`).join('\n')

/** Consigne complète : étapes numérotées puis exemples de sorties attendues (modifiable avant publication). */
export function instructionsWithExamples(m: ExerciseMetadata, examplesLabel: string): string {
  const examples = m.expectedOutputs ?? []
  if (!examples.length) return numbered(m.instructions)
  return `${numbered(m.instructions)}\n\n${examplesLabel} :\n${examples.map((e) => `- ${e}`).join('\n')}`
}

export interface CreatedExercise {
  id: string
  title: string
  tests: number
  status: 'draft' | 'published'
  verified: number | null
  message: string
}

export interface Generated {
  title: string
  description: string
  instructions: string
  starterCode: string
  studentFilename: string
  testCount: number
  reviewReasons: string[]
  needsReview: boolean
}

const TEXT_EXT = /\.(py|md|markdown|txt|json|ya?ml|rst)$/i
const SKIP = /(^|\/)(__pycache__|\.git|\.venv|venv|node_modules|\.idea|\.vscode)(\/|$)/

/** Filtre les fichiers d'un dossier choisi par le professeur avant l'envoi (le serveur refiltre). */
export function keepForImport(path: string, size: number): boolean {
  return TEXT_EXT.test(path) && !SKIP.test(path) && size <= 300 * 1024
}
