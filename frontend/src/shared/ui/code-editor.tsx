import { lazy, Suspense, useState } from 'react'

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
  /** Monaco aussi sur téléphone (coloration Python) ; sinon zone de texte simple sur petit écran. */
  monacoOnMobile?: boolean
}

function PlainEditor({ value, onChange, readOnly, height, label }: Omit<CodeEditorProps, 'monacoOnMobile'>) {
  // Texte local : la frappe reste fluide même si le parent ne renvoie pas chaque frappe (live coding) ;
  // une nouvelle valeur venue du parent remplace le texte.
  const [text, setText] = useState(value)
  const [prev, setPrev] = useState(value)
  if (value !== prev) {
    setPrev(value)
    setText(value)
  }
  return (
    <textarea
      aria-label={label}
      spellCheck={false}
      // Clavier mobile : pas de majuscule ni de correction automatiques (« print » ne doit pas devenir « Print »).
      autoCapitalize="off"
      autoCorrect="off"
      autoComplete="off"
      className="w-full rounded-lg border border-border bg-surface p-3 font-mono text-sm"
      style={{ height }}
      value={text}
      readOnly={readOnly}
      onChange={(e) => {
        setText(e.target.value)
        onChange?.(e.target.value)
      }}
    />
  )
}

/** Éditeur Monaco (chargé à la demande) ; zone de texte simple en test et pendant le chargement. */
export function CodeEditor(props: CodeEditorProps) {
  const theme = useUiStore((s) => s.theme)
  const isMobile = typeof window !== 'undefined' && window.innerWidth < 768
  const height = props.height ?? (isMobile ? '240px' : 'max(300px, calc(100vh - 500px))')
  const plain = <PlainEditor value={props.value} onChange={props.onChange} readOnly={props.readOnly} label={props.label} height={height} />
  if (import.meta.env.MODE === 'test' || (isMobile && !props.monacoOnMobile)) return plain
  return (
    <div className="overflow-hidden rounded-lg border border-border" style={{ pointerEvents: 'auto' }} aria-label={props.label} role="group">
      <Suspense fallback={plain}>
        <Monaco
          height={height}
          language="python"
          theme={theme === 'dark' ? 'tek-dark' : 'tek-light'}
          value={props.value}
          onChange={(v) => props.onChange?.(v ?? '')}
          options={{ readOnly: props.readOnly, minimap: { enabled: false }, fontSize: isMobile ? 15 : 14, tabSize: 4, lineNumbersMinChars: isMobile ? 2 : 4, padding: { top: 10 }, scrollBeyondLastLine: false, automaticLayout: true, ariaLabel: props.label }}
        />
      </Suspense>
    </div>
  )
}
