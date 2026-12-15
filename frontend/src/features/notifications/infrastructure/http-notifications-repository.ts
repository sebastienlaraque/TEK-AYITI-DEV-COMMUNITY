import { z } from 'zod'

import { http } from '@/shared/lib/http'

import type { NotificationsRepository } from '../application/ports'
import type { NotificationInbox } from '../domain/notification'

const inboxSchema = z.object({
  unread: z.number().int().nonnegative(),
  results: z.array(z.object({
    id: z.number().int(), kind: z.string(), title: z.string(), body: z.string(), link: z.string(),
    created_at: z.string(), read: z.boolean(),
  })),
})

export function toInbox(raw: unknown): NotificationInbox {
  const d = inboxSchema.parse(raw)
  return {
    unread: d.unread,
    items: d.results.map((n) => ({ id: n.id, kind: n.kind, title: n.title, body: n.body, link: n.link,
      createdAt: new Date(n.created_at), read: n.read })),
  }
}

export const httpNotificationsRepository: NotificationsRepository = {
  latest: async () => toInbox(await http.get('/notifications/')),
  markRead: async (ids) => { await http.post('/notifications/read/', ids ? { ids } : {}) },
}
