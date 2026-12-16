// @vitest-environment node
import { describe, expect, it } from 'vitest'

import { lockdownWorkerScope } from './worker-lockdown'

/** Faux WorkerGlobalScope : fetch & co. sont sur le prototype, comme dans un vrai worker. */
function fakeScope() {
  const proto = { fetch: () => 'net', XMLHttpRequest: class {}, WebSocket: class {}, importScripts: () => 'net' }
  const scope = Object.create(proto) as Record<string, unknown>
  Object.assign(scope, { setTimeout: globalThis.setTimeout, setInterval: globalThis.setInterval, indexedDB: {}, navigator: { sendBeacon: () => true } })
  return scope
}

describe('lockdownWorkerScope (audit P1)', () => {
  // Un seul test : le verrou modifie Function.prototype de façon irréversible (fichier exécuté à part).
  it("retire le réseau et la compilation de code, sans gêner l'usage normal des fonctions", () => {
    const scope = fakeScope()
    lockdownWorkerScope(scope as unknown as typeof globalThis)

    for (const name of ['fetch', 'XMLHttpRequest', 'WebSocket', 'importScripts', 'indexedDB']) {
      expect(scope[name], name).toBeUndefined()
    }
    expect((scope.navigator as Record<string, unknown>).sendBeacon).toBeUndefined()
    expect(() => (scope.setTimeout as (h: unknown) => void)('1+1')).toThrow(/interdite/)
    expect(() => (scope.eval as (s: string) => unknown)('1+1')).toThrow(/interdite/)
    expect(() => (scope.Function as (s: string) => unknown)('return 1')).toThrow(/interdite/)
    expect(() => (function () {}).constructor('return 1')).toThrow(/interdite/)
    expect(() => (async function () {}).constructor('return 1')).toThrow(/interdite/)
    // Identité conservée (Pyodide s'en sert) : instanceof et prototype fonctionnent toujours.
    expect((() => 1) instanceof (scope.Function as typeof Function)).toBe(true)
    expect(Math.max.apply(null, [1, 3])).toBe(3)
  })
})
