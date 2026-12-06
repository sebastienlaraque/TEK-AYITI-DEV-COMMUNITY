import type { LearningRepository } from './ports'

/** Use cases Learning : validation légère côté client, l'autorité reste le serveur. */
export function makeLearningUseCases(repo: LearningRepository) {
  return {
    tree: () => repo.tree(),
    createFolder: (name: string, parentId: string | null) => repo.createFolder(name.trim(), parentId),
    renameFolder: (id: string, name: string) => repo.updateFolder(id, { name: name.trim() }),
    moveFolder: (id: string, parentId: string | null) => repo.updateFolder(id, { parentId }),
    deleteFolder: (id: string) => repo.deleteFolder(id),
    placeExercise: (exerciseId: string, folderId: string | null) => repo.placeExercise(exerciseId, folderId),
    myProgress: () => repo.myProgress(),
    leaderboard: () => repo.leaderboard(),
    students: () => repo.students(),
    student: (id: string) => repo.student(id),
    teachers: () => repo.teachers(),
  }
}

export type LearningUseCases = ReturnType<typeof makeLearningUseCases>
