import { Send } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'

import { cn } from '@/shared/lib/cn'
import { errorMessage } from '@/shared/lib/error-message'
import { formatDate } from '@/shared/lib/format'
import { Alert } from '@/shared/ui/alert'
import { Button } from '@/shared/ui/button'
import { Textarea } from '@/shared/ui/input'
import { ErrorState, LoadingState } from '@/shared/ui/states'

import { useSendMessage, useThread } from './hooks'

/** Conversation privée (exercice, étudiant) : l'étudiant, le professeur de l'exercice et les administrateurs. */
export function ThreadPanel({ exerciseId, studentId, compact = false }: { exerciseId: string; studentId?: string; compact?: boolean }) {
  const { t, i18n } = useTranslation()
  const thread = useThread(exerciseId, studentId)
  const send = useSendMessage(exerciseId, studentId)
  const [content, setContent] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const count = thread.data?.messages.length ?? 0
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'nearest' })
  }, [count])
  if (thread.isPending) return <LoadingState />
  if (thread.isError) return <ErrorState message={errorMessage(thread.error, t)} onRetry={() => void thread.refetch()} />
  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    if (content.trim()) send.mutate(content, { onSuccess: () => setContent('') })
  }
  return (
    <div className="space-y-3">
      <div role="log" aria-live="polite" aria-label={t('messages.conversation')} className={cn('space-y-2 overflow-y-auto rounded-lg border border-border bg-surface-muted p-3', compact ? 'max-h-64' : 'max-h-[55vh]')}>
        {thread.data.messages.length === 0 && <p className="text-sm text-muted-foreground">{t('messages.emptyThread')}</p>}
        {thread.data.messages.map((m) => (
          <div key={m.id} className={cn('flex', m.mine ? 'justify-end' : 'justify-start')}>
            <div className={cn('max-w-[85%] rounded-card px-3 py-2 text-sm', m.mine ? 'bg-accent text-accent-foreground' : 'bg-surface')}>
              {!m.mine && <p className="text-xs font-bold">{m.author.fullName}</p>}
              <p className="whitespace-pre-wrap break-words">{m.content}</p>
              <p className={cn('mt-1 text-[10px]', m.mine ? 'text-accent-foreground/80' : 'text-muted-foreground')}>
                {formatDate(m.sentAt, i18n.language, true)}{m.mine && m.readAt && ` · ${t('messages.read')}`}
              </p>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form onSubmit={onSubmit} className="flex items-end gap-2">
        <Textarea aria-label={t('messages.yourMessage')} placeholder={t('messages.yourMessage')} rows={2} maxLength={2000} value={content}
          onChange={(e) => setContent(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) onSubmit(e) }} />
        <Button type="submit" size="icon" aria-label={t('messages.send')} loading={send.isPending} disabled={!content.trim()}>
          {!send.isPending && <Send className="size-4" aria-hidden />}
        </Button>
      </form>
      {send.isError && <Alert tone="error">{errorMessage(send.error, t)}</Alert>}
    </div>
  )
}
