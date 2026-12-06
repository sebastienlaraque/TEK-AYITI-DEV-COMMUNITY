import { Medal } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { Card } from '@/shared/ui/card'
import { PageHeader } from '@/shared/ui/page-header'
import { EmptyState, ErrorState, LoadingState } from '@/shared/ui/states'

import { useLeaderboard } from '../hooks'

const MEDALS = ['text-amber-500', 'text-slate-400', 'text-amber-700']

export function LeaderboardPage() {
  const { t } = useTranslation()
  const board = useLeaderboard()
  if (board.isPending) return <LoadingState />
  if (board.isError) return <ErrorState message={errorMessage(board.error, t)} onRetry={() => void board.refetch()} />
  const { rows, me } = board.data
  return (
    <div className="space-y-6">
      <PageHeader title={t('learning.leaderboardTitle')} intro={t('learning.leaderboardIntro')} />
      {me && !rows.some((r) => r.me) && (
        <Card className="border-accent">{t('learning.myRank', { rank: me.rank, points: me.points })}</Card>
      )}
      {rows.length === 0 ? (
        <EmptyState title={t('learning.leaderboardEmpty')} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[520px] text-sm">
            <thead className="bg-surface-muted text-left text-xs uppercase tracking-wide text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-3">#</th>
                <th scope="col" className="px-4 py-3">{t('users.name')}</th>
                <th scope="col" className="px-4 py-3">{t('profile.group')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.points')}</th>
                <th scope="col" className="px-4 py-3 text-right">{t('learning.done')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map((r) => (
                <tr key={r.studentId} className={cn(r.me && 'bg-accent/10 font-semibold')} aria-current={r.me ? 'true' : undefined}>
                  <td className="px-4 py-3 tabular-nums">
                    <span className="inline-flex items-center gap-1">
                      {r.rank <= 3 && <Medal className={cn('size-4', MEDALS[r.rank - 1])} aria-hidden />}
                      {r.rank}
                    </span>
                  </td>
                  <td className="px-4 py-3"><Link to={`/membres/${r.studentId}`} className="hover:text-accent">{r.fullName}</Link>{r.me && ` (${t('learning.you')})`}</td>
                  <td className="px-4 py-3 text-muted-foreground">{r.groupName || '—'}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.points}</td>
                  <td className="px-4 py-3 text-right tabular-nums">{r.done}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
