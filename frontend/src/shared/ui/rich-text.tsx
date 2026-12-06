import { Fragment } from 'react'

import { cn } from '@/shared/lib/cn'

/** Texte simple avec paragraphes, `code en ligne` et blocs ```code```. Aucun HTML interprété (pas d'injection). */
export function RichText({ text, className }: { text: string; className?: string }) {
  const blocks = text.split(/```(?:python)?\n?([\s\S]*?)```/g)
  return (
    <div className={cn('space-y-3', className)}>
      {blocks.map((block, i) =>
        i % 2 === 1 ? (
          <pre key={i} className="overflow-x-auto rounded-lg bg-surface-muted p-3 font-mono text-xs">{block.trimEnd()}</pre>
        ) : (
          block.split(/\n{2,}/).filter((p) => p.trim()).map((para, j) => (
            <p key={`${i}-${j}`} className="whitespace-pre-wrap">
              {para.split(/`([^`]+)`/g).map((part, k) =>
                k % 2 === 1 ? <code key={k} className="rounded bg-surface-muted px-1 py-0.5 font-mono text-[0.85em]">{part}</code> : <Fragment key={k}>{part}</Fragment>,
              )}
            </p>
          ))
        ),
      )}
    </div>
  )
}
