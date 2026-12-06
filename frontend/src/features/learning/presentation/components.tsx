import { CheckCircle2, Circle, CircleDot } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { Badge } from '@/shared/ui/page-header'

import type { ProgressState } from '../domain/learning'

export function StateBadge({ state }: { state: ProgressState }) {
  const { t } = useTranslation()
  if (state === 'done') return <Badge tone="success"><CheckCircle2 className="size-3.5" aria-hidden />{t('learning.state.done')}</Badge>
  if (state === 'in_progress') return <Badge tone="warning"><CircleDot className="size-3.5" aria-hidden />{t('learning.state.in_progress')}</Badge>
  return <Badge><Circle className="size-3.5" aria-hidden />{t('learning.state.todo')}</Badge>
}

export function OnlineDot({ online }: { online: boolean }) {
  const { t } = useTranslation()
  return (
    <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
      <span aria-hidden className={`size-2 rounded-full ${online ? 'bg-success' : 'bg-border'}`} />
      <span className="sr-only">{online ? t('tracking.online') : t('tracking.offline')}</span>
    </span>
  )
}
