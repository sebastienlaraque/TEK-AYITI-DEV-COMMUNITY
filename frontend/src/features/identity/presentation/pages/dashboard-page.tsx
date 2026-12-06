import { BookOpen, Code2, FolderGit2, GraduationCap, Layers, MessagesSquare, ShieldCheck, Users, type LucideIcon } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Card } from '@/shared/ui/card'
import { LoadingState } from '@/shared/ui/states'

import { firstName, type Role } from '../../domain/user'
import { useCurrentUser } from '../hooks'

interface Tile {
  key: string
  icon: LucideIcon
  to?: string
}

const TILES: Record<Role, Tile[]> = {
  student: [
    { key: 'learning', icon: BookOpen },
    { key: 'exercises', icon: Code2, to: '/exercices' },
    { key: 'community', icon: MessagesSquare },
    { key: 'projects', icon: FolderGit2 },
  ],
  mentor: [
    { key: 'exercises', icon: Code2, to: '/gestion/exercices' },
    { key: 'mentoring', icon: GraduationCap },
    { key: 'community', icon: MessagesSquare },
    { key: 'projects', icon: FolderGit2 },
  ],
  admin: [
    { key: 'manageUsers', icon: Users, to: '/admin/utilisateurs' },
    { key: 'exercises', icon: Code2, to: '/gestion/exercices' },
    { key: 'content', icon: Layers },
    { key: 'moderation', icon: ShieldCheck },
    { key: 'projects', icon: FolderGit2 },
  ],
}

export function DashboardPage() {
  const { t } = useTranslation()
  const { data: user } = useCurrentUser()
  if (!user) return <LoadingState />
  const intro = { student: 'dashboard.studentIntro', mentor: 'dashboard.mentorIntro', admin: 'dashboard.adminIntro' }[user.role]

  return (
    <div className="space-y-8">
      <header className="rounded-2xl bg-brand-navy p-6 text-white sm:p-8">
        <p className="text-sm font-semibold text-blue-200">{t(`roles.${user.role}`)}</p>
        <h1 className="mt-1 text-2xl font-extrabold sm:text-3xl">{t('dashboard.hello', { name: firstName(user.fullName) })}</h1>
        <p className="mt-2 text-slate-200">{t(intro)}</p>
      </header>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {TILES[user.role].map(({ key, icon: Icon, to }) => {
          const body = (
            <Card className="h-full space-y-3 transition-colors hover:border-accent">
              <Icon className="size-6 text-accent" aria-hidden />
              <h2 className="font-bold">{t(`dashboard.${key}`)}</h2>
              {!to && <p className="inline-block rounded-full bg-surface-muted px-2 py-0.5 text-xs text-muted-foreground">{t('dashboard.comingSoon')}</p>}
            </Card>
          )
          return (
            <li key={key}>
              {to ? (
                <Link to={to} className="block h-full rounded-2xl">
                  {body}
                </Link>
              ) : (
                body
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
