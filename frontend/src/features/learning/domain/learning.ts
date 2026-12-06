/** Domaine Learning côté client : parcours, progression, palmarès et suivi. */

export type ProgressState = 'todo' | 'in_progress' | 'done'

export interface Folder {
  id: string
  name: string
  parentId: string | null
  position: number
  done: number
  total: number
  canEdit: boolean
}

export interface ExerciseProgress {
  exerciseId: string
  title: string
  difficulty: 'easy' | 'medium' | 'hard'
  status: 'draft' | 'published' | 'archived'
  isActive: boolean
  maxAttempts: number
  folderId: string | null
  bestScore: number | null
  attempts: number
  state: ProgressState
  timeSpentSeconds: number
  lastSubmissionAt: string | null
}

export interface Tree {
  folders: Folder[]
  exercises: ExerciseProgress[]
}

export interface Summary {
  total: number
  done: number
  inProgress: number
  points: number
  averageBest: number | null
  timeSpentSeconds: number
  percent: number
}

export interface LeaderRow {
  rank: number
  studentId: string
  fullName: string
  groupName: string
  points: number
  done: number
  attempted: number
  me: boolean
}

export interface Person {
  id: string
  fullName: string
  email: string
  status: string
  groupName: string
  createdAt: string | null
  lastActivityAt: string | null
}

export type StudentRow = Person & Summary & { lastSubmissionAt: string | null }

export interface TeacherRow extends Person {
  role: string
  exercisesTotal: number
  published: number
  drafts: number
  archived: number
  submissionsReceived: number
  studentsReached: number
  averageScore: number | null
}

export interface TreeNode {
  folder: Folder
  children: TreeNode[]
  exercises: ExerciseProgress[]
}

/** Construit l'arborescence (dossiers triés, exercices rangés) ; les exercices sans dossier restent à la racine. */
export function buildTree(tree: Tree): { roots: TreeNode[]; loose: ExerciseProgress[] } {
  const nodes = new Map<string, TreeNode>(tree.folders.map((f) => [f.id, { folder: f, children: [], exercises: [] }]))
  const roots: TreeNode[] = []
  for (const node of nodes.values()) {
    const parent = node.folder.parentId ? nodes.get(node.folder.parentId) : undefined
    if (parent) parent.children.push(node)
    else roots.push(node)
  }
  const loose: ExerciseProgress[] = []
  for (const e of tree.exercises) {
    const node = e.folderId ? nodes.get(e.folderId) : undefined
    if (node) node.exercises.push(e)
    else loose.push(e)
  }
  return { roots, loose }
}

/** Chemin « Cours › Chapitre » d'un dossier, pour les listes déroulantes. */
export function folderPath(folders: Folder[], id: string): string {
  const byId = new Map(folders.map((f) => [f.id, f]))
  const parts: string[] = []
  let current = byId.get(id)
  const seen = new Set<string>()
  while (current && !seen.has(current.id)) {
    seen.add(current.id)
    parts.unshift(current.name)
    current = current.parentId ? byId.get(current.parentId) : undefined
  }
  return parts.join(' › ')
}

export function isOnline(lastActivityAt: string | null, now: number = Date.now()): boolean {
  return !!lastActivityAt && now - new Date(lastActivityAt).getTime() <= 5 * 60_000
}
