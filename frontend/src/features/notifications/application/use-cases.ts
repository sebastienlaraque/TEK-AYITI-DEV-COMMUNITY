import type { NotificationsRepository } from './ports'

export function makeNotificationsUseCases(repo: NotificationsRepository) {
  return {
    latest: () => repo.latest(),
    markAllRead: () => repo.markRead(),
    markRead: (id: number) => repo.markRead([id]),
  }
}

export type NotificationsUseCases = ReturnType<typeof makeNotificationsUseCases>
