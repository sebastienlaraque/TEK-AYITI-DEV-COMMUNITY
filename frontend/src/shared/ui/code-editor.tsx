import { lazy, Suspense, useState } from 'react'
import { useTranslation } from 'react-i18next'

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
  /** Nom affiché dans l'onglet de l'éditeur (souvent le nom du fichier, ex. « main.py »). */
  label: string
}

export const EDITOR_CREDIT = 'by TEK-AYITI | LARAQUE Sebastien'

function PlainEditor({ value, onChange, readOnly, height, label }: CodeEditorProps) {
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
      className="block w-full resize-none bg-[var(--editor-bg)] p-3 font-mono text-sm text-[var(--editor-fg)] outline-none"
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

/** Logo Python (deux serpents bleu et jaune), dessiné en SVG pour ne dépendre d'aucune ressource externe. */
function PythonIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden>
      <path fill="#3776AB" d="M11.9 1.5c-5.3 0-5 2.3-5 2.3v2.4h5.1V7H4.9S1.5 6.6 1.5 12s3 5.2 3 5.2h1.8v-2.5s-.1-3 2.9-3h5.1s2.8 0 2.8-2.7V4.4s.4-2.9-5.2-2.9zM9.1 3.1a.9.9 0 1 1 0 1.8.9.9 0 0 1 0-1.8z" />
      <path fill="#FFD43B" d="M12.1 22.5c5.3 0 5-2.3 5-2.3v-2.4H12V17h7.1s3.4.4 3.4-5-3-5.2-3-5.2h-1.8v2.5s.1 3-2.9 3H9.7s-2.8 0-2.8 2.7v4.6s-.4 2.9 5.2 2.9zm2.8-1.6a.9.9 0 1 1 0-1.8.9.9 0 0 1 0 1.8z" />
    </svg>
  )
}

/**
 * Éditeur Python de la plateforme, présenté comme un IDE : onglet du fichier, zone Monaco colorée
 * (sur ordinateur comme sur téléphone) et barre d'état. Zone de texte simple en test et pendant le chargement.
 */
export function CodeEditor(props: CodeEditorProps) {
  const { t } = useTranslation()
  const theme = useUiStore((s) => s.theme)
  const isMobile = typeof window !== 'undefined' && window.innerWidth < 768
  const height = props.height ?? (isMobile ? '320px' : 'max(320px, calc(100vh - 500px))')
  const plain = <PlainEditor value={props.value} onChange={props.onChange} readOnly={props.readOnly} label={props.label} height={height} />
  const lines = props.value.split('\n').length
  return (
    <div
      className="overflow-hidden rounded-xl border border-[var(--editor-border)] bg-[var(--editor-bg)] shadow-sm"
      style={{ pointerEvents: 'auto' }}
    >
      <div className="flex items-center gap-2 border-b border-[var(--editor-border)] bg-[var(--editor-chrome)] px-3 py-1.5">
        <span className="flex gap-1.5" aria-hidden>
          <span className="size-2.5 rounded-full bg-[#FF5F57]" />
          <span className="size-2.5 rounded-full bg-[#FEBC2E]" />
          <span className="size-2.5 rounded-full bg-[#28C840]" />
        </span>
        <span className="ml-2 inline-flex min-w-0 items-center gap-1.5 rounded-md border-b-2 border-[#3776AB] bg-[var(--editor-bg)] px-2.5 py-1 font-mono text-xs font-semibold text-[var(--editor-fg)]">
          <PythonIcon className="size-3.5 shrink-0" />
          <span className="truncate">{props.label}</span>
        </span>
        {props.readOnly && <span className="ml-auto rounded bg-[var(--editor-border)] px-1.5 py-0.5 text-[0.65rem] font-semibold uppercase tracking-wide text-[var(--editor-muted)]">{t('shell.editorReadOnly')}</span>}
      </div>
      {import.meta.env.MODE === 'test' ? plain : (
        <Suspense fallback={plain}>
          <Monaco
            height={height}
            language="python"
            theme={theme === 'dark' ? 'tek-dark' : 'tek-light'}
            value={props.value}
            onChange={(v) => props.onChange?.(v ?? '')}
            options={{
              readOnly: props.readOnly,
              minimap: { enabled: false },
              fontSize: isMobile ? 15 : 14,
              fontFamily: "'JetBrains Mono', 'Fira Code', Consolas, 'Courier New', monospace",
              fontLigatures: true,
              tabSize: 4,
              insertSpaces: true,
              lineNumbersMinChars: isMobile ? 2 : 3,
              padding: { top: 12, bottom: 12 },
              scrollBeyondLastLine: false,
              automaticLayout: true,
              renderLineHighlight: 'all',
              bracketPairColorization: { enabled: true },
              guides: { indentation: true, bracketPairs: true },
              smoothScrolling: true,
              cursorBlinking: 'smooth',
              // Téléphone : retour à la ligne et pas de marge de pliage, pour garder de la place au code.
              wordWrap: isMobile ? 'on' : 'off',
              folding: !isMobile,
              glyphMargin: false,
              ariaLabel: props.label,
            }}
          />
        </Suspense>
      )}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-0.5 bg-[#3776AB] px-3 py-1 text-[0.7rem] font-medium text-white">
        <span className="inline-flex items-center gap-1"><PythonIcon className="size-3" />Python 3</span>
        <span className="opacity-80">UTF-8</span>
        <span className="opacity-80">{t('shell.editorLines', { count: lines })}</span>
        <span className="ml-auto font-semibold tracking-wide">{EDITOR_CREDIT}</span>
      </div>
    </div>
  )
}
