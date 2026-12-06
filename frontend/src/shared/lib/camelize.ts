/** Convertit récursivement les clés snake_case de l'API en camelCase (les valeurs ne sont pas modifiées). */
type CamelCase<S extends string> = S extends `${infer H}_${infer T}` ? `${H}${Capitalize<CamelCase<T>>}` : S

export type Camelized<T> = T extends readonly (infer U)[]
  ? Camelized<U>[]
  : T extends Record<string, unknown>
    ? { [K in keyof T as K extends string ? CamelCase<K> : K]: Camelized<T[K]> }
    : T

const toCamel = (key: string) => key.replace(/_([a-z0-9])/g, (_, c: string) => c.toUpperCase())

export function camelize<T>(value: unknown): T {
  if (Array.isArray(value)) return value.map((v) => camelize(v)) as T
  if (value !== null && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [toCamel(k), camelize(v)])) as T
  }
  return value as T
}

/** Paramètres de requête : ignore les valeurs vides. */
export function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '' && v !== false)
  if (!entries.length) return ''
  return `?${new URLSearchParams(entries.map(([k, v]) => [k, v === true ? '1' : String(v)])).toString()}`
}
