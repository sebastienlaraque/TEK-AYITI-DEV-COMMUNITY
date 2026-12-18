import {
  BarChart3, BookOpen, Code2, FileUp, FolderGit2, GraduationCap, LayoutDashboard, Mail, MessagesSquare, Radio, ShieldCheck, Trophy, Users, UsersRound,
  type LucideIcon,
} from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { StudentBento } from '@/features/exercises/presentation/student-bento'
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
    <div className="space-y-8">
      <header className="space-y-1.5 border-b border-border pb-6">
        <p className="text-sm font-semibold text-muted-foreground">{t(`roles.${user.role}`)}</p>
        <h1 className="text-[clamp(2rem,1.5rem+1.6vw,2.75rem)] font-bold tracking-[-0.025em]">{t('dashboard.hello', { name: firstName(user.fullName) })}</h1>
        <p className="max-w-[60ch] text-muted-foreground">{t(intro)}</p>
      </header>
      {user.role === 'student' && <StudentBento />}
      <section aria-labelledby="raccourcis" className="space-y-3">
        <h2 id="raccourcis" className="text-xl font-semibold">{t('dashboard.shortcuts')}</h2>
        {/* Une seule surface découpée en lignes : les raccourcis se lisent comme une liste, pas comme une mosaïque de cartes. */}
        <ul className="grid overflow-hidden rounded-card border border-border bg-surface sm:grid-cols-2 lg:grid-cols-3">
          {TILES[user.role].map(({ key, icon: Icon, to }) => (
            <li key={key} className="-mb-px -mr-px border-b border-r border-border">
              <Link to={to} className="group flex h-full items-start gap-3.5 p-4 no-underline transition-colors hover:bg-surface-muted focus-visible:bg-surface-muted">
                <span className="grid size-10 shrink-0 place-items-center rounded-lg bg-accent-surface text-accent transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                  <Icon className="size-5" aria-hidden />
                </span>
                <span className="min-w-0 space-y-0.5">
                  <span className="block font-semibold text-heading">{t(`dashboard.${key}`)}</span>
                  <span className="block text-sm text-muted-foreground">{t(`dashboard.${key}Help`)}</span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}
