import { Plus } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { Button } from '@/shared/ui/button'
import { Card } from '@/shared/ui/card'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { DifficultyBadge } from '../components'
import { useManagedList } from '../hooks'

export function ManageListPage() {
  const { t } = useTranslation()
  const [mine, setMine] = useState(false)
  const list = useManagedList(mine)
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold">{t('exercises.manageTitle')}</h1>
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline"><Link to="/gestion/import">{t('admin.import.title')}</Link></Button>
          <Button asChild variant="accent"><Link to="/gestion/exercices/nouveau"><Plus className="size-4" aria-hidden /> {t('exercises.newExercise')}</Link></Button>
        </div>
      </div>
      <label className="inline-flex items-center gap-2 text-sm">
        <input type="checkbox" className="size-4" checked={mine} onChange={(e) => setMine(e.target.checked)} /> {t('exercises.mine')}
      </label>
      {list.isPending ? <LoadingState /> : list.isError ? <ErrorState message={errorMessage(list.error, t)} onRetry={() => void list.refetch()} /> :
        list.data.length === 0 ? <EmptyState title={t('exercises.manageEmpty')} /> : (
          <Card className="overflow-x-auto p-0">
            <table className="w-full min-w-[640px] text-left text-sm">
              <caption className="sr-only">{t('exercises.manageTitle')}</caption>
              <thead className="border-b border-border bg-surface-muted text-xs uppercase text-muted-foreground">
                <tr>
                  <th scope="col" className="px-4 py-3">{t('exercises.title')}</th>
                  <th scope="col" className="px-4 py-3">{t('users.status')}</th>
                  <th scope="col" className="px-4 py-3"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((e) => (
                  <tr key={e.id} className="border-b border-border last:border-0">
                    <td className="px-4 py-3">
                      <div className="font-semibold">{e.title}</div>
                      <div className="mt-1 flex items-center gap-2"><DifficultyBadge value={e.difficulty} /><code className="text-xs text-muted-foreground">{e.studentFilename}</code></div>
                    </td>
                    <td className="px-4 py-3">
                      {t(`exercises.status.${e.status}`)}{!e.isActive && <> · {t('exercises.inactive')}</>}
                    </td>
                    <td className="space-x-2 whitespace-nowrap px-4 py-3 text-right">
                      <Button asChild variant="outline" size="sm"><Link to={`/gestion/exercices/${e.id}`}>{e.canEdit ? t('exercises.edit') : t('exercises.view')}</Link></Button>
                      {e.canEdit && <Button asChild variant="ghost" size="sm"><Link to={`/gestion/exercices/${e.id}/soumissions`}>{t('exercises.submissions')}</Link></Button>}
                      {e.canEdit && <Button asChild variant="ghost" size="sm"><Link to={`/gestion/exercices/${e.id}/direct`}>{t('live.short')}</Link></Button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
    </div>
  )
}
