import { Flag } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'

import { errorMessage } from '@/shared/lib/error-message'
import { timeAgo } from '@/shared/lib/format'
import { Alert } from '@/shared/ui/alert'
import { Avatar } from '@/shared/ui/avatar'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'

import type { Author } from '../domain/community'
import { useReport } from './hooks'

export function AuthorLine({ author, date }: { author: Author; date?: string }) {
  const { t, i18n } = useTranslation()
  return (
    <span className="inline-flex items-center gap-2 text-sm">
      <Avatar userId={author.id} name={author.fullName} version={author.avatarVersion} size="sm" />
      {author.id ? <Link to={`/membres/${author.id}`} className="font-semibold hover:text-accent">{author.fullName}</Link> : <span className="font-semibold">{author.fullName}</span>}
      {author.role && author.role !== 'student' && <span className="text-xs text-accent">{t(`roles.${author.role}`)}</span>}
      {date && <span className="text-xs text-muted-foreground">· {timeAgo(date, i18n.language)}</span>}
    </span>
  )
}

/** Texte saisi par un utilisateur : retours à la ligne conservés, jamais interprété comme du HTML. */
export function PlainText({ text, className = '' }: { text: string; className?: string }) {
  return <p className={`whitespace-pre-wrap break-words ${className}`}>{text}</p>
}

export function ReportButton({ targetType, targetId }: { targetType: 'topic' | 'reply' | 'project' | 'feedback'; targetId: string }) {
  const { t } = useTranslation()
  const report = useReport()
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    report.mutate({ targetType, targetId, reason }, { onSuccess: () => { setOpen(false); setReason('') } })
  }
  if (report.isSuccess && !open) return <span className="text-xs text-muted-foreground">{t('moderation.reported')}</span>
  return (
    <div>
      <Button variant="ghost" size="sm" onClick={() => setOpen((o) => !o)} aria-expanded={open}>
        <Flag className="size-3.5" aria-hidden />{t('moderation.report')}
      </Button>
      {open && (
        <form onSubmit={onSubmit} className="mt-2 space-y-2">
          <Textarea aria-label={t('moderation.reason')} placeholder={t('moderation.reason')} rows={2} maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} required minLength={3} />
          {report.isError && <Alert tone="error">{errorMessage(report.error, t)}</Alert>}
          <Button type="submit" size="sm" variant="outline" loading={report.isPending}>{t('moderation.send')}</Button>
        </form>
      )}
    </div>
  )
}
