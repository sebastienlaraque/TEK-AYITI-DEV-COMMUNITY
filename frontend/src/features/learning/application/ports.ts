import type { ExerciseProgress, Folder, LeaderRow, Person, StudentRow, Summary, TeacherRow, Tree } from '../domain/learning'

export interface LearningRepository {
  tree(): Promise<Tree>
  createFolder(name: string, parentId: string | null): Promise<Folder>
  updateFolder(id: string, changes: { name?: string; parentId?: string | null; position?: number }): Promise<Folder>
  deleteFolder(id: string): Promise<{ exercisesMoved: number }>
  placeExercise(exerciseId: string, folderId: string | null): Promise<void>
  myProgress(): Promise<{ summary: Summary; exercises: ExerciseProgress[] }>
  leaderboard(): Promise<{ rows: LeaderRow[]; me: LeaderRow | null }>
  students(): Promise<StudentRow[]>
  student(id: string): Promise<{ student: Person; summary: Summary; exercises: ExerciseProgress[] }>
  teachers(): Promise<TeacherRow[]>
}
