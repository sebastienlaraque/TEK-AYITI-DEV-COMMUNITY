import type { PythonRunner } from '@/features/exercises/application/ports'

import type { ScriptRunner } from '../application/ports'

const MODULE = 'live_coding'

/**
 * Réutilise le Web Worker Pyodide des exercices : le script est importé comme un module par un « test »
 * d'une ligne, ce qui capture sa sortie (print) et ses erreurs. Résultat indicatif, client_reported.
 */
export function pyodideScriptRunner(runner: PythonRunner): ScriptRunner {
  return {
    async runScript(code) {
      const r = await runner.run({ filename: `${MODULE}.py`, code, tests: [{ name: 'live', content: `import ${MODULE}`, teacherMessage: '' }] })
      if (r.status === 'compile_error') return { output: r.detail, ok: false }
      if (r.status === 'timeout') return { output: 'timeout', ok: false }
      if (r.status === 'unavailable') return { output: r.detail || 'unavailable', ok: false }
      const file = r.files[0]
      const errors = (file?.tests ?? []).filter((t) => t.outcome !== 'passed').map((t) => t.message)
      const output = [file?.stdout ?? '', ...errors].filter(Boolean).join('\n')
      return { output, ok: r.status === 'completed' && errors.length === 0 }
    },
  }
}
