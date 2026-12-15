/** Notification de la cloche : ce qui concerne l'utilisateur et qu'il n'a pas fait lui-même. */
export interface AppNotification {
  id: number
  kind: string
  title: string
  body: string
  link: string
  createdAt: Date
  read: boolean
}

export interface NotificationInbox {
  unread: number
  items: AppNotification[]
}
