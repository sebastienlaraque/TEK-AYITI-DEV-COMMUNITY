import { lazy, Suspense } from 'react'

import { useUiStore } from '@/shared/stores/ui-store'

// Monaco auto-hébergé : monaco-setup configure le chargeur avant le premier rendu de l'éditeur.
const Monaco = lazy(async () => {
  await import('./monaco-setup')
  return import('@monaco-editor/react')
})

interface CodeEditorProps {
  value: string
  onChange?: (value: string) => void
  readOnly?: boolean
  height?: string
  label: string
}

function PlainEditor({ value, onChange, readOnly, height, label }: CodeEditorProps) {
  return (
    <textarea
      aria-label={label}
      spellCheck={false}
      className="w-full rounded-lg border border-border bg-surface p-3 font-mono text-sm"
      style={{ height }}
      value={value}
      readOnly={readOnly}
      onChange={(e) => onChange?.(e.target.value)}
    />
  )
}

/** Éditeur Monaco (chargé à la demande) ; zone de texte simple en test et pendant le chargement. */
export function CodeEditor(props: CodeEditorProps) {
  const theme = useUiStore((s) => s.theme)
  const isMobile = typeof window !== 'undefined' && window.innerWidth < 768
  const height = props.height ?? (isMobile ? '240px' : 'max(300px, calc(100vh - 500px))')
  if (import.meta.env.MODE === 'test' || isMobile) return <PlainEditor {...props} height={height} />
  return (
    <div className="overflow-hidden rounded-lg border border-border" style={{ pointerEvents: 'auto' }} aria-label={props.label} role="group">
      <Suspense fallback={<PlainEditor {...props} height={height} />}>
        <Monaco
          height={height}
          language="python"
          theme={theme === 'dark' ? 'vs-dark' : 'light'}
          value={props.value}
          onChange={(v) => props.onChange?.(v ?? '')}
          options={{ readOnly: props.readOnly, minimap: { enabled: false }, fontSize: 14, tabSize: 4, scrollBeyondLastLine: false, automaticLayout: true, ariaLabel: props.label }}
        />
      </Suspense>
    </div>
  )
}
