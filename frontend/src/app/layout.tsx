import { Code2, FolderKanban, Home, LogOut, Map as MapIcon, Menu, MessageSquare, MessagesSquare, Moon, Radio, Shield, Sun, Users, X } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useUnread } from '@/features/community/presentation/hooks'
import { NotificationBell } from '@/features/notifications/presentation/notification-bell'
import { hasRole, type User } from '@/features/identity/domain/user'
import { useCurrentUser, useLogout } from '@/features/identity/presentation/hooks'
import { LANGUAGES, type Language } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'
import { useUiStore } from '@/shared/stores/ui-store'
import { Avatar } from '@/shared/ui/avatar'
import { Button } from '@/shared/ui/button'
import { Logo } from '@/shared/ui/logo'

/** Liens de la barre navy (design de référence) : gris clair, survol translucide, actif bleuté. */
function navClass({ isActive }: { isActive: boolean }) {
  return cn(
    'inline-flex min-h-11 items-center gap-1.5 rounded-lg px-2.5 py-2 text-[0.9rem] font-medium no-underline transition-colors',
    isActive ? 'bg-blue-600/35 text-white' : 'text-slate-300 hover:bg-white/8 hover:text-white',
  )
}

function SkipLink() {
  const { t } = useTranslation()
  return (
    <a href="#contenu" className="absolute -left-[999px] top-0 z-[100] bg-accent px-3 py-2 text-white focus:left-2 focus:top-2">
      {t('common.skipToContent')}
    </a>
  )
}

/** Langue + thème, sur fond navy. */
function Controls() {
  const { t } = useTranslation()
  const { theme, toggleTheme, language, setLanguage } = useUiStore()
  return (
    <div className="flex items-center gap-1">
      <select
        aria-label={t('nav.language')}
        className="min-h-11 cursor-pointer rounded-lg border border-white/30 bg-transparent px-2 text-sm font-semibold text-white [&>option]:text-slate-900"
        value={language}
        onChange={(e) => setLanguage(e.target.value as Language)}
      >
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>
            {l.code.toUpperCase()}
          </option>
        ))}
      </select>
      <Button variant="onDark" size="icon" className="border-transparent" aria-label={t('nav.theme')} onClick={toggleTheme}>
        {theme === 'dark' ? <Sun className="size-5" aria-hidden /> : <Moon className="size-5" aria-hidden />}
      </Button>
    </div>
  )
}

function Footer() {
  const { t } = useTranslation()
  return (
    <footer className="border-t border-border px-4 py-6 text-center text-[0.8rem] tracking-[0.02em] text-muted-foreground">
      <p>
        <b className="text-heading">TEK-AYITI</b> Dev<span className="text-accent">Community</span> · {t('shell.footer')}
      </p>
      <p className="mt-1 text-[0.75rem]">
        by <b className="text-heading">TEK-AYITI</b> <span aria-hidden>|</span> <span className="font-semibold text-accent">LARAQUE Sebastien</span>
      </p>
    </footer>
  )
}

/** Lien vertical de la barre latérale (modèle classroom) : icône + libellé, actif bleuté. */
function sideClass({ isActive }: { isActive: boolean }) {
  return cn(
    'flex min-h-11 items-center gap-3 rounded-xl px-3 py-2 text-[0.92rem] font-medium no-underline transition-colors [&>svg]:size-5 [&>svg]:shrink-0',
    isActive ? 'bg-blue-600/35 text-white' : 'text-slate-300 hover:bg-white/8 hover:text-white',
  )
}

function UnreadBadge({ count }: { count: number }) {
  if (count <= 0) return null
  return (
    <span aria-hidden className="ml-auto inline-grid h-5 min-w-5 place-items-center rounded-full bg-red-600 px-1.5 text-[0.72rem] font-bold leading-none text-white">
      {count}
    </span>
  )
}

/**
 * Barre latérale des utilisateurs connectés, sur le modèle de l'app classroom :
 * quelques entrées principales en haut, les fonctions communautaires dans « Plus »,
 * et en bas l'utilisateur, la langue, le thème et la déconnexion.
 */
function Sidebar({ user, onNavigate, onLogout, loggingOut }: {
  user: User
  onNavigate: () => void
  onLogout: () => void
  loggingOut: boolean
}) {
  const { t } = useTranslation()
  const unread = useUnread(true).data ?? 0
  const teacher = hasRole(user, 'mentor', 'admin')
  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <Link to="/tableau-de-bord" onClick={onNavigate} className="hidden rounded-md px-2 py-1 no-underline lg:block" aria-label="TEK-AYITI DevCommunity — accueil">
        <Logo tone="dark" size={36} />
      </Link>
      <nav aria-label={t('nav.mainNav')} className="flex flex-col gap-1">
        <NavLink to="/tableau-de-bord" className={sideClass} onClick={onNavigate}><Home aria-hidden />{t('nav.home')}</NavLink>
        {teacher ? (
          <>
            <NavLink to="/gestion/exercices" className={sideClass} onClick={onNavigate}><Code2 aria-hidden />{t('nav.exercises')}</NavLink>
            <NavLink to="/suivi" className={sideClass} onClick={onNavigate}><Users aria-hidden />{t('nav.students')}</NavLink>
          </>
        ) : (
          <NavLink to="/exercices" className={sideClass} onClick={onNavigate}><Code2 aria-hidden />{t('nav.exercises')}</NavLink>
        )}
        <NavLink to="/live" className={sideClass} onClick={onNavigate}><Radio aria-hidden />{t('nav.live')}</NavLink>
        <NavLink
          to="/messages"
          className={sideClass}
          onClick={onNavigate}
          aria-label={unread ? t('nav.messagesUnread', { count: unread }) : undefined}
        >
          <MessageSquare aria-hidden />{t('nav.messages')}<UnreadBadge count={unread} />
        </NavLink>
        {hasRole(user, 'admin') && <NavLink to="/admin" end className={sideClass} onClick={onNavigate}><Shield aria-hidden />{t('nav.admin')}</NavLink>}
      </nav>
      <div className="flex flex-col gap-1">
        <span className="px-3 pt-2 text-[0.72rem] font-semibold uppercase tracking-[0.08em] text-slate-400">{t('nav.more')}</span>
        <NavLink to="/parcours" className={sideClass} onClick={onNavigate}><MapIcon aria-hidden />{t('nav.paths')}</NavLink>
        <NavLink to="/communaute" className={sideClass} onClick={onNavigate}><MessagesSquare aria-hidden />{t('nav.community')}</NavLink>
        <NavLink to="/projets" className={sideClass} onClick={onNavigate}><FolderKanban aria-hidden />{t('nav.projects')}</NavLink>
      </div>
      <div className="mt-auto flex flex-col gap-2 border-t border-white/15 pt-3">
        <NavLink
          to="/profil"
          onClick={onNavigate}
          aria-label={`${t('nav.profile')} (${user.fullName})`}
          className={({ isActive }) => cn('flex min-h-11 items-center gap-2.5 rounded-xl p-1.5 text-white no-underline hover:bg-white/8', isActive && 'bg-white/8')}
        >
          <Avatar userId={user.id} name={user.fullName} version={user.avatarVersion} size="sm" />
          <span className="flex min-w-0 flex-col text-[0.85rem] font-semibold leading-tight">
            <span className="truncate">{user.fullName}</span>
            <small className="font-normal text-slate-400">{t(`roles.${user.role}`)}</small>
          </span>
        </NavLink>
        <div className="flex items-center justify-between gap-2">
          <Controls />
          <Button variant="onDark" size="icon" className="border-transparent" aria-label={t('nav.logout')} title={t('nav.logout')} onClick={onLogout} loading={loggingOut}>
            <LogOut className="size-5" aria-hidden />
          </Button>
        </div>
      </div>
    </div>
  )
}

/** En-tête des visiteurs non connectés (inchangé). */
function GuestHeader() {
  const { t } = useTranslation()
  const { mobileNavOpen, setMobileNavOpen } = useUiStore()
  const close = () => setMobileNavOpen(false)
  const links = (
    <>
      <NavLink to="/connexion" className={navClass} onClick={close}>{t('nav.login')}</NavLink>
      <Button asChild size="sm" className="min-h-10"><Link to="/inscription" onClick={close}>{t('nav.register')}</Link></Button>
    </>
  )
  return (
    <header className="sticky top-0 z-40 border-b-[3px] border-brand-blue bg-brand-navy text-white">
      <div className="mx-auto flex max-w-[1180px] flex-wrap items-center gap-3 px-4 py-2.5 xl:gap-5">
        <Link to="/" className="rounded-md no-underline" aria-label="TEK-AYITI DevCommunity — accueil">
          <Logo tone="dark" size={36} />
        </Link>
        <nav aria-label={t('nav.mainNav')} className="hidden flex-1 flex-wrap items-center gap-1 lg:flex">
          {links}
        </nav>
        <div className="ml-auto hidden items-center gap-2 lg:flex">
          <Controls />
        </div>
        <Button
          variant="onDark"
          size="sm"
          className="ml-auto lg:hidden"
          aria-label={t('nav.menu')}
          aria-expanded={mobileNavOpen}
          aria-controls="menu-mobile"
          onClick={() => setMobileNavOpen(!mobileNavOpen)}
        >
          {mobileNavOpen ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
        </Button>
        {mobileNavOpen && (
          <nav id="menu-mobile" aria-label={t('nav.mainNav')} className="flex basis-full flex-col gap-1 border-t border-white/15 pt-3 lg:hidden">
            {links}
            <div className="pt-2"><Controls /></div>
          </nav>
        )}
      </div>
    </header>
  )
}

export function AppLayout() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  const { mobileNavOpen, setMobileNavOpen } = useUiStore()
  const close = () => setMobileNavOpen(false)
  // Le menu mobile se referme à chaque changement de page (logo, bouton retour, redirection), pas seulement via ses liens.
  const { pathname } = useLocation()
  useEffect(() => {
    setMobileNavOpen(false)
  }, [pathname, setMobileNavOpen])

  const onLogout = () => logout.mutate(undefined, { onSettled: () => navigate('/', { replace: true }) })

  if (!user) {
    return (
      <div className="flex min-h-dvh flex-col">
        <SkipLink />
        <GuestHeader />
        <main id="contenu" className="mx-auto w-full max-w-[1180px] flex-1 px-4 pb-12 pt-6">
          <Outlet />
        </main>
        <Footer />
      </div>
    )
  }

  const sidebar = <Sidebar user={user} onNavigate={close} onLogout={onLogout} loggingOut={logout.isPending} />
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_1fr]">
      <SkipLink />
      <aside className="sticky top-0 hidden h-dvh overflow-y-auto border-r-[3px] border-brand-blue bg-brand-navy text-white lg:block">
        {sidebar}
      </aside>
      {/* Mobile : barre compacte + tiroir avec la même barre latérale. */}
      <header className="sticky top-0 z-40 flex items-center gap-3 border-b-[3px] border-brand-blue bg-brand-navy px-4 py-2.5 text-white lg:hidden">
        <Link to="/tableau-de-bord" className="rounded-md no-underline" aria-label="TEK-AYITI DevCommunity — accueil">
          <Logo tone="dark" size={32} />
        </Link>
        <NotificationBell className="ml-auto" />
        <Button
          variant="onDark"
          size="sm"
          aria-label={t('nav.menu')}
          aria-expanded={mobileNavOpen}
          aria-controls="menu-mobile"
          onClick={() => setMobileNavOpen(!mobileNavOpen)}
        >
          {mobileNavOpen ? <X className="size-5" aria-hidden /> : <Menu className="size-5" aria-hidden />}
        </Button>
      </header>
      {mobileNavOpen && (
        <div id="menu-mobile" className="fixed inset-x-0 bottom-0 top-[60px] z-30 overflow-y-auto bg-brand-navy text-white lg:hidden">
          {sidebar}
        </div>
      )}
      <div className="flex min-w-0 flex-col">
        <div className="hidden justify-end px-4 pt-3 lg:flex">
          <NotificationBell />
        </div>
        <main id="contenu" className="mx-auto w-full max-w-[1180px] flex-1 px-4 pb-12 pt-4">
          <Outlet />
        </main>
        <Footer />
      </div>
    </div>
  )
}

/** Pages de connexion / inscription : plein écran navy, sans barre de navigation (design de référence). */
export function AuthLayout() {
  return (
    <>
      <SkipLink />
      <Outlet />
    </>
  )
}
