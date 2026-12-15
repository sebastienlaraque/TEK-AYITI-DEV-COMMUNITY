import type { NotificationInbox } from '../domain/notification'

export interface NotificationsRepository {
  latest(): Promise<NotificationInbox>
  /** Sans identifiants : toutes les notifications non lues. */
  markRead(ids?: number[]): Promise<void>
}
