/**
 * Monaco servi par le site lui-même (paquet npm compilé par Vite) et non plus par le CDN jsdelivr (audit M3) :
 * la CSP n'autorise plus aucun script tiers pour l'éditeur, et la version (dont DOMPurify) est celle de
 * package-lock.json. Chargé à la demande avec l'éditeur.
 *
 * Même contenu que monaco-editor/esm/vs/editor/editor.main.js (fonctions de l'éditeur, coloration Python),
 * sans les autres langages ni les services TypeScript/CSS/HTML/JSON et leurs workers (≈ 9 Mo inutiles).
 * Après une mise à jour de monaco-editor, comparer cette liste avec editor.main.js.
 */
import { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-esm/editor/editor.api.js'
import EditorWorker from 'monaco-esm/editor/editor.worker.js?worker'
import 'monaco-esm/languages/definitions/python/register.js'
import 'monaco-esm/editor/contrib/anchorSelect/browser/anchorSelect.js'
import 'monaco-esm/editor/contrib/bracketMatching/browser/bracketMatching.js'
import 'monaco-esm/editor/contrib/caretOperations/browser/transpose.js'
import 'monaco-esm/editor/contrib/clipboard/browser/clipboard.js'
import 'monaco-esm/editor/contrib/codeAction/browser/codeActionContributions.js'
import 'monaco-esm/editor/browser/widget/codeEditor/codeEditorWidget.js'
import 'monaco-esm/editor/contrib/codelens/browser/codelensController.js'
import 'monaco-esm/base/browser/ui/codicons/codicon/codicon.css'
import 'monaco-esm/editor/contrib/colorPicker/browser/colorPickerContribution.js'
import 'monaco-esm/editor/contrib/comment/browser/comment.js'
import 'monaco-esm/editor/contrib/contextmenu/browser/contextmenu.js'
import 'monaco-esm/editor/contrib/cursorUndo/browser/cursorUndo.js'
import 'monaco-esm/editor/browser/widget/diffEditor/diffEditor.contribution.js'
import 'monaco-esm/editor/contrib/diffEditorBreadcrumbs/browser/contribution.js'
import 'monaco-esm/editor/contrib/dnd/browser/dnd.js'
import 'monaco-esm/editor/contrib/documentSymbols/browser/documentSymbols.js'
import 'monaco-esm/editor/contrib/dropOrPasteInto/browser/dropIntoEditorContribution.js'
import 'monaco-esm/features/find/register.js'
import 'monaco-esm/editor/contrib/floatingMenu/browser/floatingMenu.contribution.js'
import 'monaco-esm/editor/contrib/folding/browser/folding.js'
import 'monaco-esm/editor/contrib/fontZoom/browser/fontZoom.js'
import 'monaco-esm/editor/contrib/format/browser/formatActions.js'
import 'monaco-esm/editor/contrib/gotoError/browser/gotoError.js'
import 'monaco-esm/editor/standalone/browser/quickAccess/standaloneGotoLineQuickAccess.js'
import 'monaco-esm/editor/contrib/gotoSymbol/browser/link/goToDefinitionAtPosition.js'
import 'monaco-esm/editor/contrib/gpu/browser/gpuActions.js'
import 'monaco-esm/editor/contrib/hover/browser/hoverContribution.js'
import 'monaco-esm/editor/contrib/indentation/browser/indentation.js'
import 'monaco-esm/editor/contrib/inlayHints/browser/inlayHintsContribution.js'
import 'monaco-esm/editor/contrib/inlineCompletions/browser/inlineCompletions.contribution.js'
import 'monaco-esm/editor/contrib/inlineProgress/browser/inlineProgress.js'
import 'monaco-esm/editor/contrib/inPlaceReplace/browser/inPlaceReplace.js'
import 'monaco-esm/editor/contrib/insertFinalNewLine/browser/insertFinalNewLine.js'
import 'monaco-esm/editor/standalone/browser/inspectTokens/inspectTokens.js'
import 'monaco-esm/editor/standalone/browser/iPadShowKeyboard/iPadShowKeyboard.js'
import 'monaco-esm/editor/contrib/lineSelection/browser/lineSelection.js'
import 'monaco-esm/editor/contrib/linesOperations/browser/linesOperations.js'
import 'monaco-esm/editor/contrib/linkedEditing/browser/linkedEditing.js'
import 'monaco-esm/editor/contrib/links/browser/links.js'
import 'monaco-esm/editor/contrib/longLinesHelper/browser/longLinesHelper.js'
import 'monaco-esm/editor/contrib/middleScroll/browser/middleScroll.contribution.js'
import 'monaco-esm/editor/contrib/multicursor/browser/multicursor.js'
import 'monaco-esm/editor/contrib/parameterHints/browser/parameterHints.js'
import 'monaco-esm/editor/contrib/placeholderText/browser/placeholderText.contribution.js'
import 'monaco-esm/editor/standalone/browser/quickAccess/standaloneCommandsQuickAccess.js'
import 'monaco-esm/editor/standalone/browser/quickAccess/standaloneHelpQuickAccess.js'
import 'monaco-esm/editor/standalone/browser/quickAccess/standaloneGotoSymbolQuickAccess.js'
import 'monaco-esm/editor/contrib/readOnlyMessage/browser/contribution.js'
import 'monaco-esm/editor/standalone/browser/referenceSearch/standaloneReferenceSearch.js'
import 'monaco-esm/editor/contrib/rename/browser/rename.js'
import 'monaco-esm/editor/contrib/sectionHeaders/browser/sectionHeaders.js'
import 'monaco-esm/editor/contrib/semanticTokens/browser/viewportSemanticTokens.js'
import 'monaco-esm/editor/contrib/smartSelect/browser/smartSelect.js'
import 'monaco-esm/editor/contrib/snippet/browser/snippetController2.js'
import 'monaco-esm/editor/contrib/stickyScroll/browser/stickyScrollContribution.js'
import 'monaco-esm/editor/contrib/suggest/browser/suggestInlineCompletions.js'
import 'monaco-esm/editor/standalone/browser/toggleHighContrast/toggleHighContrast.js'
import 'monaco-esm/editor/contrib/toggleTabFocusMode/browser/toggleTabFocusMode.js'
import 'monaco-esm/editor/contrib/tokenization/browser/tokenization.js'
import 'monaco-esm/editor/contrib/unicodeHighlighter/browser/unicodeHighlighter.js'
import 'monaco-esm/editor/contrib/unusualLineTerminators/browser/unusualLineTerminators.js'
import 'monaco-esm/editor/contrib/wordHighlighter/browser/wordHighlighter.js'
import 'monaco-esm/editor/contrib/wordOperations/browser/wordOperations.js'
import 'monaco-esm/editor/contrib/wordPartOperations/browser/wordPartOperations.js'
import 'monaco-esm/editor/browser/coreCommands.js'
import 'monaco-esm/editor/contrib/caretOperations/browser/caretOperations.js'
import 'monaco-esm/editor/contrib/dropOrPasteInto/browser/copyPasteContribution.js'
import 'monaco-esm/editor/contrib/find/browser/findController.js'
import 'monaco-esm/editor/contrib/gotoSymbol/browser/goToCommands.js'
import 'monaco-esm/editor/contrib/gotoError/browser/markerSelectionStatus.js'
import 'monaco-esm/editor/contrib/semanticTokens/browser/documentSemanticTokens.js'
import 'monaco-esm/editor/contrib/structuralDiff/common/structuralDiff.contribution.js'
import 'monaco-esm/editor/contrib/suggest/browser/suggestController.js'
import 'monaco-esm/editor/common/standaloneStrings.js'
import 'monaco-esm/base/browser/ui/codicons/codicon/codicon-modifiers.css'

self.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco: monaco as typeof import('monaco-editor') })

// Thèmes de la plateforme : mots-clés Python bien distincts (violet), chaînes (vert), nombres (orange),
// fonctions et types intégrés (bleu), commentaires (gris italique). Utilisés par CodeEditor.
monaco.editor.defineTheme('tek-dark', {
  base: 'vs-dark',
  inherit: true,
  rules: [
    { token: 'keyword', foreground: 'C792EA', fontStyle: 'bold' },
    { token: 'string.escape', foreground: '89DDFF' },
    { token: 'tag', foreground: 'FFCB6B' },
    { token: 'string', foreground: 'C3E88D' },
    { token: 'number', foreground: 'F78C6C' },
    { token: 'comment', foreground: '7F8C98', fontStyle: 'italic' },
    { token: 'identifier', foreground: 'E6EDF3' },
    { token: 'type', foreground: '82AAFF' },
    { token: 'delimiter', foreground: '89DDFF' },
    { token: 'operator', foreground: '89DDFF' },
  ],
  colors: { 'editor.background': '#0F172A', 'editor.lineHighlightBackground': '#1E293B80', 'editor.lineHighlightBorder': '#00000000', 'editorLineNumber.foreground': '#475569', 'editorLineNumber.activeForeground': '#FFD43B', 'editorCursor.foreground': '#FFD43B', 'editor.selectionBackground': '#3776AB66', 'editorIndentGuide.background1': '#1E293B' },
})
monaco.editor.defineTheme('tek-light', {
  base: 'vs',
  inherit: true,
  rules: [
    { token: 'keyword', foreground: '7C3AED', fontStyle: 'bold' },
    { token: 'string.escape', foreground: '0E7490' },
    { token: 'tag', foreground: 'A16207' },
    { token: 'string', foreground: '15803D' },
    { token: 'number', foreground: 'C2410C' },
    { token: 'comment', foreground: '64748B', fontStyle: 'italic' },
    { token: 'identifier', foreground: '0F172A' },
    { token: 'type', foreground: '1D4ED8' },
    { token: 'delimiter', foreground: '0E7490' },
    { token: 'operator', foreground: '0E7490' },
  ],
  colors: { 'editor.background': '#FFFFFF', 'editor.lineHighlightBackground': '#F1F5F9', 'editor.lineHighlightBorder': '#00000000', 'editorLineNumber.foreground': '#94A3B8', 'editorLineNumber.activeForeground': '#3776AB', 'editorCursor.foreground': '#3776AB', 'editor.selectionBackground': '#3776AB33' },
})
