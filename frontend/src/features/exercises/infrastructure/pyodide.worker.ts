/// <reference lib="webworker" />
import { PYTHON_HARNESS } from './python-harness'
import { lockdownWorkerScope } from './worker-lockdown'

// Pyodide (CPython compilé en WebAssembly) chargé depuis le CDN jsdelivr, version figée.
const PYODIDE_URL = 'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'

interface PyodideApi {
  runPythonAsync(code: string): Promise<unknown>
  globals: { set(name: string, value: unknown): void }
  setStdout(opts: { batched: (s: string) => void }): void
}

let ready: Promise<PyodideApi> | null = null

async function load(): Promise<PyodideApi> {
  const mod = (await import(/* @vite-ignore */ `${PYODIDE_URL}pyodide.mjs`)) as { loadPyodide: (o: { indexURL: string }) => Promise<PyodideApi> }
  const py = await mod.loadPyodide({ indexURL: PYODIDE_URL })
  // Python chargé : plus aucun accès réseau ni compilation de JavaScript pour le code exécuté ensuite (audit P1).
  lockdownWorkerScope(self)
  return py
}

self.onmessage = async (event: MessageEvent<{ id: number; payload?: string; warmUp?: boolean }>) => {
  const { id, payload, warmUp } = event.data
  try {
    const py = await (ready ??= load())
    // Python est prêt : le chronomètre d'exécution peut démarrer (le téléchargement n'est pas compté)
    self.postMessage({ id, phase: 'started' })
    if (warmUp || payload === undefined) {
      self.postMessage({ id, ok: true, warm: true })
      return
    }
    let printed = ''
    py.setStdout({ batched: (s) => (printed += s + '\n') })
    py.globals.set('payload', payload)
    await py.runPythonAsync(PYTHON_HARNESS).catch((e: unknown) => {
      if (!String(e).includes('SystemExit')) throw e
    })
    const line = printed.trim().split('\n').pop() ?? '{}'
    self.postMessage({ id, ok: true, result: JSON.parse(line) })
  } catch (e) {
    self.postMessage({ id, ok: false, error: String(e).slice(0, 500) })
  }
}
