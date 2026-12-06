import { camelize } from '@/shared/lib/camelize'
import { http } from '@/shared/lib/http'

import type { LearningRepository } from '../application/ports'

export const httpLearningRepository: LearningRepository = {
  tree: async () => camelize(await http.get('/learning/tree/')),
  createFolder: async (name, parentId) => camelize(await http.post('/manage/folders/', { name, parent_id: parentId })),
  updateFolder: async (id, c) => {
    const body: Record<string, unknown> = {}
    if (c.name !== undefined) body.name = c.name
    if (c.parentId !== undefined) body.parent_id = c.parentId
    if (c.position !== undefined) body.position = c.position
    return camelize(await http.patch(`/manage/folders/${id}/`, body))
  },
  deleteFolder: async (id) => camelize(await http.request(`/manage/folders/${id}/`, 'DELETE')),
  placeExercise: (exerciseId, folderId) => http.request(`/manage/exercises/${exerciseId}/folder/`, 'PUT', { folder_id: folderId }),
  myProgress: async () => camelize(await http.get('/learning/progress/')),
  leaderboard: async () => camelize(await http.get('/learning/leaderboard/')),
  students: async () => camelize(await http.get('/tracking/students/')),
  student: async (id) => camelize(await http.get(`/tracking/students/${id}/`)),
  teachers: async () => camelize(await http.get('/tracking/teachers/')),
}
