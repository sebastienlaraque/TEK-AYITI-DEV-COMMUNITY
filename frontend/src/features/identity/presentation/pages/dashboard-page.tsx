import {
  BarChart3, BookOpen, Code2, FileUp, FolderGit2, GraduationCap, LayoutDashboard, Mail, MessagesSquare, ShieldCheck, Trophy, Users, UsersRound,
  type LucideIcon,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Card } from '@/shared/ui/card'
import { LoadingState } from '@/shared/ui/states'

import { firstName, type Role } from '../../domain/user'
import { useCurrentUser } from '../hooks'

interface Tile {
  key: string
  icon: LucideIcon
  to: string
}

const common: Tile[] = [
  { key: 'community', icon: MessagesSquare, to: '/communaute' },
  { key: 'projects', icon: FolderGit2, to: '/projets' },
  { key: 'messages', icon: Mail, to: '/messages' },
]

const TILES: Record<Role, Tile[]> = {
  student: [
    { key: 'learning', icon: BookOpen, to: '/parcours' },
    { key: 'exercises', icon: Code2, to: '/exercices' },
    { key: 'progress', icon: BarChart3, to: '/progression' },
    { key: 'leaderboard', icon: Trophy, to: '/palmares' },
    ...common,
  ],
  mentor: [
    { key: 'exercises', icon: Code2, to: '/gestion/exercices' },
    { key: 'learning', icon: BookOpen, to: '/parcours' },
    { key: 'mentoring', icon: GraduationCap, to: '/suivi' },
    { key: 'content', icon: FileUp, to: '/gestion/import' },
    { key: 'moderation', icon: ShieldCheck, to: '/moderation' },
    { key: 'leaderboard', icon: Trophy, to: '/palmares' },
    ...common,
  ],
  admin: [
    { key: 'admin', icon: LayoutDashboard, to: '/admin' },
    { key: 'manageUsers', icon: Users, to: '/admin/utilisateurs' },
    { key: 'exercises', icon: Code2, to: '/gestion/exercices' },
    { key: 'content', icon: FileUp, to: '/gestion/import' },
    { key: 'spaces', icon: UsersRound, to: '/communautes' },
    { key: 'mentoring', icon: GraduationCap, to: '/suivi' },
    { key: 'moderation', icon: ShieldCheck, to: '/moderation' },
    { key: 'learning', icon: BookOpen, to: '/parcours' },
    ...common,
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
        {TILES[user.role].map(({ key, icon: Icon, to }) => (
          <li key={key}>
            <Link to={to} className="block h-full rounded-2xl">
              <Card className="h-full space-y-2 transition-colors hover:border-accent">
                <Icon className="size-6 text-accent" aria-hidden />
                <h2 className="font-bold">{t(`dashboard.${key}`)}</h2>
                <p className="text-sm text-muted-foreground">{t(`dashboard.${key}Help`)}</p>
              </Card>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
