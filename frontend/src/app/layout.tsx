import { LogOut, Menu, Moon, Sun, X } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'

import { hasRole, initials } from '@/features/identity/domain/user'
import { useCurrentUser, useLogout } from '@/features/identity/presentation/hooks'
import { LANGUAGES, type Language } from '@/shared/i18n'
import { cn } from '@/shared/lib/cn'
import { useUiStore } from '@/shared/stores/ui-store'
import { Button } from '@/shared/ui/button'
import { Logo } from '@/shared/ui/logo'

const YEAR = new Date().getFullYear()

function navClass({ isActive }: { isActive: boolean }) {
  return cn(
    'rounded-lg px-3 py-2 text-sm font-semibold transition-colors min-h-11 inline-flex items-center',
    isActive ? 'bg-surface-muted text-foreground' : 'text-muted-foreground hover:text-foreground',
  )
}

function Controls() {
  const { t } = useTranslation()
  const { theme, toggleTheme, language, setLanguage } = useUiStore()
  return (
    <div className="flex items-center gap-1">
      <select
        aria-label={t('nav.language')}
        className="min-h-11 rounded-lg border border-border bg-surface px-2 text-sm"
        value={language}
        onChange={(e) => setLanguage(e.target.value as Language)}
      >
        {LANGUAGES.map((l) => (
          <option key={l.code} value={l.code}>
            {l.code.toUpperCase()}
          </option>
        ))}
      </select>
      <Button variant="ghost" size="icon" aria-label={t('nav.theme')} onClick={toggleTheme}>
        {theme === 'dark' ? <Sun className="size-5" aria-hidden /> : <Moon className="size-5" aria-hidden />}
      </Button>
    </div>
  )
}

export function AppLayout() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const { data: user } = useCurrentUser()
  const logout = useLogout()
  const { mobileNavOpen, setMobileNavOpen } = useUiStore()
  const close = () => setMobileNavOpen(false)

  const links = user ? (
    <>
      <NavLink to="/tableau-de-bord" className={navClass} onClick={close}>{t('nav.dashboard')}</NavLink>
      {hasRole(user, 'student') && <NavLink to="/exercices" className={navClass} onClick={close}>{t('nav.exercises')}</NavLink>}
      {hasRole(user, 'mentor', 'admin') && <NavLink to="/gestion/exercices" className={navClass} onClick={close}>{t('nav.manage')}</NavLink>}
      {hasRole(user, 'admin') && <NavLink to="/admin/utilisateurs" className={navClass} onClick={close}>{t('nav.users')}</NavLink>}
      <NavLink to="/profil" className={navClass} onClick={close}>{t('nav.profile')}</NavLink>
    </>
  ) : (
    <>
      <NavLink to="/connexion" className={navClass} onClick={close}>{t('nav.login')}</NavLink>
      <Button asChild variant="accent" size="sm"><Link to="/inscription" onClick={close}>{t('nav.register')}</Link></Button>
    </>
  )

  const onLogout = () => logout.mutate(undefined, { onSettled: () => navigate('/', { replace: true }) })

  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#contenu" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:p-2">
        {t('common.skipToContent')}
      </a>
      <header className="sticky top-0 z-40 border-b border-border bg-background/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-2">
          <Link to={user ? '/tableau-de-bord' : '/'} aria-label="TEK-AYITI DevCommunity — accueil">
            <Logo className="h-9 sm:h-10" />
          </Link>
          <nav aria-label={t('nav.mainNav')} className="hidden items-center gap-1 md:flex">
            {links}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            <Controls />
            {user && (
              <>
                <span aria-hidden className="grid size-9 place-items-center rounded-full bg-accent text-xs font-bold text-accent-foreground">
                  {initials(user.fullName)}
                </span>
                <Button variant="ghost" size="icon" aria-label={t('nav.logout')} onClick={onLogout} loading={logout.isPending}>
                  {!logout.isPending && <LogOut className="size-5" aria-hidden />}
                </Button>
              </>
            )}
          </div>
          <Button
            variant="ghost"
            size="icon"
            className="md:hidden"
            aria-label={t('nav.menu')}
            aria-expanded={mobileNavOpen}
            aria-controls="menu-mobile"
            onClick={() => setMobileNavOpen(!mobileNavOpen)}
          >
            {mobileNavOpen ? <X className="size-6" aria-hidden /> : <Menu className="size-6" aria-hidden />}
          </Button>
        </div>
        {mobileNavOpen && (
          <nav id="menu-mobile" aria-label={t('nav.mainNav')} className="flex flex-col gap-1 border-t border-border px-4 py-3 md:hidden">
            {links}
            <div className="flex items-center justify-between pt-2">
              <Controls />
              {user && (
                <Button variant="outline" size="sm" onClick={onLogout}>
                  <LogOut className="size-4" aria-hidden /> {t('nav.logout')}
                </Button>
              )}
            </div>
          </nav>
        )}
      </header>
      <main id="contenu" className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:py-10">
        <Outlet />
      </main>
      <footer className="border-t border-border py-6 text-center text-xs text-muted-foreground">
        <p className="font-semibold tracking-wide">Learn Together. Build Together.</p>
        <p className="mt-1">© {YEAR} TEK-AYITI DevCommunity</p>
      </footer>
    </div>
  )
}
