import {
  BarChart3, BookOpen, Code2, FileUp, FolderGit2, GraduationCap, LayoutDashboard, Mail, MessagesSquare, Radio, ShieldCheck, Trophy, Users, UsersRound,
  type LucideIcon,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { StudentBento } from '@/features/exercises/presentation/student-bento'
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
  { key: 'live', icon: Radio, to: '/live' },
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
    <div className="space-y-5">
      <header className="rounded-[18px] border-b-[3px] border-brand-blue bg-[linear-gradient(135deg,#0B1F3B_0%,#143A6E_100%)] px-7 py-6 text-white shadow-[0_10px_30px_rgba(11,31,59,.18)]">
        <p className="text-sm font-semibold text-brand-blue-soft">{t(`roles.${user.role}`)}</p>
        <h1 className="mt-1 text-[1.6rem] font-extrabold text-white">{t('dashboard.hello', { name: firstName(user.fullName) })} 👋</h1>
        <p className="mt-1 text-slate-300">{t(intro)}</p>
      </header>
      {user.role === 'student' && <StudentBento />}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {TILES[user.role].map(({ key, icon: Icon, to }) => (
          <li key={key}>
            <Link to={to} className="block h-full rounded-card no-underline">
              <Card className="h-full space-y-2.5 border-t-[3px] border-t-brand-blue transition-[transform,box-shadow] duration-150 hover:-translate-y-0.5 hover:shadow-card-hover">
                <span className="grid size-10 place-items-center rounded-[10px] bg-brand-blue text-white"><Icon className="size-5" aria-hidden /></span>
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
