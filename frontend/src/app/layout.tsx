import { LogOut, Menu, Moon, Sun, X } from 'lucide-react'
import { useEffect } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useUnread } from '@/features/community/presentation/hooks'
import { NotificationBell } from '@/features/notifications/presentation/notification-bell'
import { hasRole } from '@/features/identity/domain/user'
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
    <footer className="px-4 py-6 text-center text-[0.8rem] tracking-[0.02em] text-muted-foreground">
      <b className="text-heading">TEK-AYITI</b> Dev<span className="text-accent">Community</span> · {t('shell.footer')}
    </footer>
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

  const unread = useUnread(!!user).data ?? 0
  const links = user ? (
    <>
      <NavLink to="/tableau-de-bord" className={navClass} onClick={close}>{t('nav.dashboard')}</NavLink>
      <NavLink to="/parcours" className={navClass} onClick={close}>{t('nav.paths')}</NavLink>
      {hasRole(user, 'student') && <NavLink to="/exercices" className={navClass} onClick={close}>{t('nav.exercises')}</NavLink>}
      {hasRole(user, 'mentor', 'admin') && <NavLink to="/gestion/exercices" className={navClass} onClick={close}>{t('nav.manageShort')}</NavLink>}
      {hasRole(user, 'mentor', 'admin') && <NavLink to="/suivi" className={navClass} onClick={close}>{t('nav.students')}</NavLink>}
      <NavLink to="/communaute" className={navClass} onClick={close}>{t('nav.community')}</NavLink>
      <NavLink to="/projets" className={navClass} onClick={close}>{t('nav.projects')}</NavLink>
      <NavLink to="/messages" className={navClass} onClick={close} aria-label={unread ? t('nav.messagesUnread', { count: unread }) : undefined}>
        {t('nav.messages')}
        {unread > 0 && (
          <span aria-hidden className="inline-grid h-5 min-w-5 place-items-center rounded-full bg-red-600 px-1.5 text-[0.72rem] font-bold leading-none text-white">
            {unread}
          </span>
        )}
      </NavLink>
      {hasRole(user, 'admin') && <NavLink to="/admin" end className={navClass} onClick={close}>{t('nav.admin')}</NavLink>}
    </>
  ) : (
    <>
      <NavLink to="/connexion" className={navClass} onClick={close}>{t('nav.login')}</NavLink>
      <Button asChild size="sm" className="min-h-10"><Link to="/inscription" onClick={close}>{t('nav.register')}</Link></Button>
    </>
  )

  const onLogout = () => logout.mutate(undefined, { onSettled: () => navigate('/', { replace: true }) })

  return (
    <div className="flex min-h-dvh flex-col">
      <SkipLink />
      <header className="sticky top-0 z-40 border-b-[3px] border-brand-blue bg-brand-navy text-white">
        <div className="mx-auto flex max-w-[1180px] flex-wrap items-center gap-3 px-4 py-2.5 xl:gap-5">
          <Link to={user ? '/tableau-de-bord' : '/'} className="rounded-md no-underline" aria-label="TEK-AYITI DevCommunity — accueil">
            <Logo tone="dark" size={36} />
          </Link>
          <nav aria-label={t('nav.mainNav')} className="hidden flex-1 flex-wrap items-center gap-1 lg:flex">
            {links}
          </nav>
          <div className="ml-auto hidden items-center gap-2 lg:flex">
            <Controls />
            {user && (
              <>
                <NotificationBell />
                <NavLink
                  to="/profil"
                  aria-label={`${t('nav.profile')} (${user.fullName})`}
                  className={({ isActive }) => cn('inline-flex min-h-11 items-center gap-2.5 rounded-full py-1 pl-1 pr-2.5 text-white no-underline hover:bg-white/8', isActive && 'bg-white/8')}
                >
                  <Avatar userId={user.id} name={user.fullName} version={user.avatarVersion} size="sm" />
                  <span className="hidden flex-col text-right text-[0.85rem] font-semibold leading-tight 2xl:flex">
                    {user.fullName}
                    <small className="font-normal text-slate-400">{t(`roles.${user.role}`)}</small>
                  </span>
                </NavLink>
                <Button variant="onDark" size="sm" onClick={onLogout} loading={logout.isPending}>
                  {t('nav.logout')}
                </Button>
              </>
            )}
          </div>
          {user && <NotificationBell className="ml-auto lg:hidden" />}
          <Button
            variant="onDark"
            size="sm"
            className={cn('lg:hidden', !user && 'ml-auto')}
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
              {user && <NavLink to="/profil" className={navClass} onClick={close}>{t('nav.profile')}</NavLink>}
              <div className="flex items-center justify-between pt-2">
                <Controls />
                {user && (
                  <Button variant="onDark" size="sm" onClick={onLogout}>
                    <LogOut className="size-4" aria-hidden /> {t('nav.logout')}
                  </Button>
                )}
              </div>
            </nav>
          )}
        </div>
      </header>
      <main id="contenu" className="mx-auto w-full max-w-[1180px] flex-1 px-4 pb-12 pt-6">
        <Outlet />
      </main>
      <Footer />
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
