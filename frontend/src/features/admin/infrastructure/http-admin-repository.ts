import { camelize, query } from '@/shared/lib/camelize'
import { http } from '@/shared/lib/http'

import type { AdminRepository, ImportSource } from '../application/ports'

const source = (s: ImportSource) => ({ files: s.files, zip_base64: s.zipBase64 ?? null })

export const httpAdminRepository: AdminRepository = {
  dashboard: async () => camelize(await http.get('/admin/dashboard/')),
  reports: async (status) => camelize(await http.get(`/moderation/reports/${query({ status })}`)),
  resolve: async (id, decision, note) => camelize(await http.post(`/moderation/reports/${id}/resolve/`, { decision, note })),
  audit: async (action, offset) => camelize(await http.get(`/admin/audit/${query({ action, offset })}`)),
  settings: async () => camelize(await http.get('/admin/settings/')),
  saveSettings: async (v) => camelize(await http.request('/admin/settings/', 'PUT', { require_registration_approval: v.requireRegistrationApproval })),
  preview: async (s) => camelize(await http.post('/manage/import/preview/', source(s))),
  apply: async (s, choices, parentFolderId, publish) => {
    const overrides = Object.fromEntries(Object.entries(choices).map(([k, c]) => [k, {
      include: c.include, title: c.title, difficulty: c.difficulty, max_attempts: c.maxAttempts,
      ...(c.description !== undefined && { short_description: c.description }),
      ...(c.instructions !== undefined && { instructions: c.instructions }),
      ...(c.hints !== undefined && { hints: c.hints }),
    }]))
    const r = await http.post<{ created: unknown }>('/manage/import/apply/', { ...source(s), overrides, parent_folder_id: parentFolderId, publish })
    return camelize(r.created)
  },
  generate: async (content, path, hidden) => camelize(await http.post('/manage/generate/', { content, path, hidden })),
  metadata: async (s, exercisePath, force) =>
    camelize(await http.post('/manage/exercise-metadata/', { ...source(s), exercise_path: exercisePath, force })),
}
