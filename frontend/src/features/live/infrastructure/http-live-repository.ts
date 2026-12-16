import { http } from '@/shared/lib/http'

import type { LiveRepository } from '../application/ports'
import { toRoom, toSummaries } from './dto'

export const httpLiveRepository: LiveRepository = {
  list: async () => toSummaries(await http.get('/live/rooms/')),
  start: async (title) => toRoom(await http.post('/live/rooms/', { title })),
  close: (roomId) => http.request(`/live/rooms/${roomId}/`, 'DELETE'),
}
