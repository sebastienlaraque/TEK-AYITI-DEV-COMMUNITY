import { z } from 'zod'

import type { LiveEvent, LiveRoomState, LiveRoomSummary, LiveRun, Person } from '../domain/live'

const person = z.object({ id: z.string(), name: z.string(), role: z.string() })
const run = z.object({ by: z.string(), output: z.string(), ok: z.boolean(), at: z.string() })
const room = z.object({
  id: z.string(), title: z.string(), host: person, code: z.string(), version: z.number().int(),
  writer_id: z.string().nullable(), open: z.boolean(), viewers: z.array(person), last_run: run.nullable(),
})
const summary = z.object({ id: z.string(), title: z.string(), host: person, viewers: z.number().int(), created_at: z.string() })

const toRun = (r: z.infer<typeof run>): LiveRun => ({ by: r.by, output: r.output, ok: r.ok, at: new Date(r.at) })
const toPeople = (p: z.infer<typeof person>[]): Person[] => p.map((x) => ({ id: x.id, name: x.name, role: x.role }))

export function toRoom(raw: unknown): LiveRoomState {
  const d = room.parse(raw)
  return {
    id: d.id, title: d.title, host: d.host, code: d.code, version: d.version, writerId: d.writer_id,
    viewers: toPeople(d.viewers), lastRun: d.last_run ? toRun(d.last_run) : null, runningBy: null, closed: !d.open,
  }
}

export function toSummaries(raw: unknown): LiveRoomSummary[] {
  return z.array(summary).parse(raw).map((s) => ({ id: s.id, title: s.title, host: s.host, viewers: s.viewers, createdAt: new Date(s.created_at) }))
}

const event = z.discriminatedUnion('type', [
  z.object({ type: z.literal('state'), room: z.unknown() }),
  z.object({ type: z.literal('update'), code: z.string(), version: z.number().int(), by: z.string() }),
  z.object({ type: z.literal('writer'), writer_id: z.string().nullable(), version: z.number().int() }),
  z.object({ type: z.literal('viewers'), viewers: z.array(person), writer_id: z.string().nullable() }),
  z.object({ type: z.literal('running'), by: z.string() }),
  z.object({ type: z.literal('run'), run }),
  z.object({ type: z.literal('closed') }),
  z.object({ type: z.literal('error'), code: z.string(), message: z.string() }),
])

/** Message WebSocket → événement de domaine ; null si le message est inconnu ou mal formé. */
export function toEvent(raw: unknown): LiveEvent | null {
  const parsed = event.safeParse(raw)
  if (!parsed.success) return null
  const e = parsed.data
  switch (e.type) {
    case 'state': return { type: 'state', room: toRoom(e.room) }
    case 'update': return e
    case 'writer': return { type: 'writer', writerId: e.writer_id, version: e.version }
    case 'viewers': return { type: 'viewers', viewers: toPeople(e.viewers), writerId: e.writer_id }
    case 'running': return e
    case 'run': return { type: 'run', run: toRun(e.run) }
    case 'closed': return e
    case 'error': return { type: 'error', code: e.code, message: e.message }
  }
}
