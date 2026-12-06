import type { PythonRunner } from '../application/ports'
import type { LocalRunResult, PublicFileResult } from '../domain/exercise'

const LOAD_TIMEOUT_MS = 120_000 // téléchargement de Pyodide (~10 Mo) : réseaux lents compris
const RUN_TIMEOUT_MS = 10_000 // exécution du code, chronométrée seulement une fois Python prêt

interface WorkerReply {
  id: number
  phase?: 'started'
  ok?: boolean
  warm?: boolean
  result?: { status: LocalRunResult['status']; detail: string; files: PublicFileResult[] }
  error?: string
}

const empty = (status: LocalRunResult['status'], detail = ''): LocalRunResult => ({ status, detail, files: [], passed: 0, total: 0 })

/** Exécution navigateur dans un Web Worker ; le worker est détruit en cas de dépassement (boucle infinie). */
export class PyodideRunner implements PythonRunner {
  private worker: Worker | null = null
  private seq = 0

  private getWorker(): Worker {
    this.worker ??= new Worker(new URL('./pyodide.worker.ts', import.meta.url), { type: 'module' })
    return this.worker
  }

  private kill() {
    this.worker?.terminate()
    this.worker = null
  }

  /** Précharge Python en arrière-plan (ouverture d'un exercice) pour que le premier « Exécuter » soit rapide. */
  warmUp(): void {
    this.getWorker().postMessage({ id: ++this.seq, warmUp: true })
  }

  run(input: Parameters<PythonRunner['run']>[0]): Promise<LocalRunResult> {
    const worker = this.getWorker()
    const id = ++this.seq
    return new Promise((resolve) => {
      let timer = setTimeout(() => {
        this.kill()
        resolve(empty('unavailable', 'chargement trop long'))
      }, LOAD_TIMEOUT_MS)
      const onMessage = (e: MessageEvent<WorkerReply>) => {
        if (e.data.id !== id) return
        if (e.data.phase === 'started') {
          clearTimeout(timer)
          timer = setTimeout(() => {
            this.kill()
            resolve(empty('timeout'))
          }, RUN_TIMEOUT_MS)
          return
        }
        clearTimeout(timer)
        worker.removeEventListener('message', onMessage)
        if (!e.data.ok || !e.data.result) {
          resolve(empty('unavailable', e.data.error ?? ''))
          return
        }
        const files = e.data.result.files
        const all = files.flatMap((f) => f.tests)
        resolve({ ...e.data.result, files, passed: all.filter((t) => t.outcome === 'passed').length, total: all.length })
      }
      worker.addEventListener('message', onMessage)
      worker.postMessage({ id, payload: JSON.stringify(input) })
    })
  }
}
