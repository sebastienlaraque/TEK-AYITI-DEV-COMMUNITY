import { Fragment, type ReactNode } from 'react'

import { cn } from '@/shared/lib/cn'

type Block =
  | { kind: 'heading'; text: string }
  | { kind: 'ul' | 'ol'; items: string[] }
  | { kind: 'table'; rows: string[][] }
  | { kind: 'p'; text: string }

function inline(text: string): ReactNode {
  return text.split(/`([^`]+)`/g).map((part, k) =>
    k % 2 === 1 ? <code key={k} className="rounded bg-surface-muted px-1 py-0.5 font-mono text-[0.85em]">{part}</code> : <Fragment key={k}>{part}</Fragment>,
  )
}

function cells(line: string): string[] {
  return line.trim().replace(/^\||\|$/g, '').split('|').map((c) => c.trim())
}

function parse(text: string): Block[] {
  const out: Block[] = []
  let para: string[] = []
  const flush = () => {
    if (para.length) out.push({ kind: 'p', text: para.join('\n') })
    para = []
  }
  for (const line of text.split('\n')) {
    let m: RegExpExecArray | null
    if (!line.trim()) {
      flush()
    } else if ((m = /^#{1,4}\s+(.+)$/.exec(line))) {
      flush()
      out.push({ kind: 'heading', text: (m[1] ?? '').trim() })
    } else if ((m = /^\s*(?:[-*•]|(\d+)[.)])\s+(.+)$/.exec(line))) {
      flush()
      const kind = m[1] ? 'ol' : 'ul'
      const last = out[out.length - 1]
      const item = m[2] ?? ''
      if (last?.kind === kind) last.items.push(item)
      else out.push({ kind, items: [item] })
    } else if (/^\s*\|.*\|\s*$/.test(line)) {
      flush()
      if (/^\s*\|[\s:|-]+\|\s*$/.test(line)) continue
      const last = out[out.length - 1]
      if (last?.kind === 'table') last.rows.push(cells(line))
      else out.push({ kind: 'table', rows: [cells(line)] })
    } else {
      para.push(line)
    }
  }
  flush()
  return out
}

function renderBlock(b: Block, key: string) {
  switch (b.kind) {
    case 'heading':
      return <h3 key={key} className="border-t border-border pt-3 text-sm font-bold first:border-0 first:pt-0">{inline(b.text)}</h3>
    case 'ul':
      return <ul key={key} className="list-disc space-y-1 pl-5">{b.items.map((it, i) => <li key={i}>{inline(it)}</li>)}</ul>
    case 'ol':
      return <ol key={key} className="list-decimal space-y-1 pl-5">{b.items.map((it, i) => <li key={i}>{inline(it)}</li>)}</ol>
    case 'table': {
      const [head = [], ...rows] = b.rows
      return (
        <div key={key} className="overflow-x-auto">
          <table className="w-full border-collapse text-left">
            <thead><tr>{head.map((c, i) => <th key={i} className="border-b border-border px-2 py-1.5 font-semibold">{inline(c)}</th>)}</tr></thead>
            <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} className="border-b border-border px-2 py-1.5 align-top">{inline(c)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )
    }
    default:
      return <p key={key} className="whitespace-pre-wrap">{inline(b.text)}</p>
  }
}

/** Texte simple : titres `###`, listes, tableaux `| a | b |`, `code en ligne` et blocs ```code```. Aucun HTML interprété. */
export function RichText({ text, className }: { text: string; className?: string }) {
  const blocks = text.split(/```(?:python)?\n?([\s\S]*?)```/g)
  return (
    <div className={cn('space-y-3', className)}>
      {blocks.map((block, i) =>
        i % 2 === 1 ? (
          <pre key={i} className="overflow-x-auto rounded-lg bg-surface-muted p-3 font-mono text-xs">{block.trimEnd()}</pre>
        ) : (
          parse(block).map((b, j) => renderBlock(b, `${i}-${j}`))
        ),
      )}
    </div>
  )
}
