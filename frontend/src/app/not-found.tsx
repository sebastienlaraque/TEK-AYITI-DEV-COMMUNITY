import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

export function NotFound() {
  const { t } = useTranslation()
  return (
    <div className="space-y-4 py-16 text-center">
      <h1 className="text-2xl font-extrabold">{t('notFound.title')}</h1>
      <Link to="/" className="font-semibold text-accent underline-offset-4 hover:underline">{t('notFound.back')}</Link>
    </div>
  )
}
