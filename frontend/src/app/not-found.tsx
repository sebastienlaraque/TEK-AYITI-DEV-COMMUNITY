import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { Button } from '@/shared/ui/button'
import { pageTitleClass } from '@/shared/ui/page-header'

export function NotFound() {
  const { t } = useTranslation()
  return (
    <div className="flex flex-col items-start gap-4 py-16 sm:py-24">
      <p aria-hidden className="font-display text-[clamp(4rem,3rem+6vw,8rem)] font-bold leading-none tracking-[-0.04em] text-input">404</p>
      <h1 className={pageTitleClass}>{t('notFound.title')}</h1>
      <Button asChild variant="outline"><Link to="/">{t('notFound.back')}</Link></Button>
    </div>
  )
}
