/**
 * Verrouillage du Web Worker Pyodide avant d'exécuter du code Python (audit P1).
 *
 * Le worker a la même origine que l'application : sans ce verrou, le code Python (module `js` de Pyodide)
 * pourrait appeler l'API avec les cookies de la personne qui clique « Exécuter ». C'est grave en live coding,
 * où un professeur peut exécuter du code écrit par un élève.
 *
 * On retire donc, une fois Pyodide chargé, tout ce qui permet une requête réseau (fetch, XHR, WebSocket,
 * importScripts, workers imbriqués…) et tout ce qui compile du JavaScript à partir d'une chaîne (eval, Function,
 * minuteurs « chaîne ») : sans cela, un `import()` dynamique compilé à la volée redonnerait accès à l'API.
 * Le worker n'a plus besoin du réseau après le chargement : la bibliothèque standard est déjà en mémoire.
 */

const NETWORK_APIS = [
  'fetch', 'XMLHttpRequest', 'WebSocket', 'WebSocketStream', 'WebTransport', 'EventSource', 'importScripts',
  'Worker', 'SharedWorker', 'BroadcastChannel', 'caches', 'indexedDB', 'cookieStore', 'Request',
] as const

/** Supprime une propriété de l'objet et de toute sa chaîne de prototypes (fetch est défini sur le prototype). */
function erase(scope: object, name: string): void {
  let target: object | null = scope
  while (target) {
    const desc = Object.getOwnPropertyDescriptor(target, name)
    if (desc) {
      if (desc.configurable) {
        delete (target as Record<string, unknown>)[name]
      } else if (desc.writable) {
        ;(target as Record<string, unknown>)[name] = undefined
      }
    }
    target = Object.getPrototypeOf(target) as object | null
  }
}

function refuse(): never {
  throw new Error('Opération interdite dans le bac à sable Python.')
}

/**
 * Constructeur de fonctions inutilisable mais qui garde son identité utile à Pyodide (`prototype`, `instanceof`) :
 * l'appeler ou l'instancier échoue, comme pour compiler du code à partir d'une chaîne.
 */
function disarm<T extends object>(ctor: T): T {
  return new Proxy(ctor, { apply: refuse, construct: refuse })
}

/** Constructeurs atteignables par `(() => {}).constructor` et ses variantes async / générateurs. */
function functionConstructors(): { proto: object; ctor: object }[] {
  return [function () {}, async function () {}, function* () {}, async function* () {}].map((sample) => {
    const proto = Object.getPrototypeOf(sample) as object
    return { proto, ctor: (proto as { constructor: object }).constructor }
  })
}

export function lockdownWorkerScope(scope: typeof globalThis = globalThis): void {
  for (const name of NETWORK_APIS) erase(scope, name)

  // navigator.sendBeacon n'existe pas dans un worker, mais on le neutralise s'il apparaît.
  const nav = (scope as unknown as { navigator?: Record<string, unknown> }).navigator
  if (nav && 'sendBeacon' in nav) erase(nav, 'sendBeacon')

  // Minuteurs : Pyodide s'en sert avec des fonctions ; une chaîne serait compilée comme du code (eval).
  for (const name of ['setTimeout', 'setInterval'] as const) {
    const original = scope[name].bind(scope) as (handler: unknown, ...rest: unknown[]) => number
    const safe = (handler: unknown, ...rest: unknown[]) => (typeof handler === 'function' ? original(handler, ...rest) : refuse())
    Object.defineProperty(scope, name, { value: safe, writable: false, configurable: false })
  }

  for (const { proto, ctor } of functionConstructors()) {
    const safe = disarm(ctor)
    Object.defineProperty(proto, 'constructor', { value: safe, writable: false, configurable: false })
    if (ctor === Function) Object.defineProperty(scope, 'Function', { value: safe, writable: false, configurable: false })
  }
  Object.defineProperty(scope, 'eval', { value: refuse, writable: false, configurable: false })
}
