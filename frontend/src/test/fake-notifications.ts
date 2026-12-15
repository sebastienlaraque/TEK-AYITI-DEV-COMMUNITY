import type { NotificationsRepository } from '@/features/notifications/application/ports'
import type { AppNotification, NotificationInbox } from '@/features/notifications/domain/notification'

/** Notifications en mémoire pour les tests de présentation. */
export class FakeNotifications implements NotificationsRepository {
  items: AppNotification[]

  constructor(items: AppNotification[] = []) {
    this.items = items
  }

  async latest(): Promise<NotificationInbox> {
    return { unread: this.items.filter((n) => !n.read).length, items: this.items.map((n) => ({ ...n })) }
  }

  async markRead(ids?: number[]) {
    this.items = this.items.map((n) => (!ids || ids.includes(n.id) ? { ...n, read: true } : n))
  }
}
