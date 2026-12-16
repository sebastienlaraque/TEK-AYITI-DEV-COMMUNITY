/** Live coding (modèle de l'app classroom) : un éditeur partagé, un seul rédacteur à la fois. Aucun import React. */

export interface Person {
  id: string
  name: string
  role: string
}

export interface LiveRun {
  by: string
  output: string
  ok: boolean
  at: Date
}

export interface LiveRoomSummary {
  id: string
  title: string
  host: Person
  viewers: number
  createdAt: Date
}

export interface LiveRoomState {
  id: string
  title: string
  host: Person
  code: string
  version: number
  writerId: string | null
  viewers: Person[]
  lastRun: LiveRun | null
  runningBy: string | null
  closed: boolean
}

/** Événements reçus du serveur (déjà validés par l'infrastructure). */
export type LiveEvent =
  | { type: 'state'; room: LiveRoomState }
  | { type: 'update'; code: string; version: number; by: string }
  | { type: 'writer'; writerId: string | null; version: number }
  | { type: 'viewers'; viewers: Person[]; writerId: string | null }
  | { type: 'running'; by: string }
  | { type: 'run'; run: LiveRun }
  | { type: 'closed' }
  | { type: 'error'; code: string; message: string }

/** Ordres envoyés au serveur. */
export type LiveCommand =
  | { op: 'edit'; code: string; version: number }
  | { op: 'pass'; user_id: string }
  | { op: 'release' }
  | { op: 'running' }
  | { op: 'run'; output: string; ok: boolean }

export const canWrite = (s: LiveRoomState | null, userId: string | undefined): boolean =>
  !!s && !s.closed && !!userId && s.writerId === userId

export const isHost = (s: LiveRoomState | null, userId: string | undefined): boolean => !!s && !!userId && s.host.id === userId

/** Professeurs et administrateurs peuvent donner (ou prendre) la main, comme l'hôte. */
export const canAssign = (s: LiveRoomState | null, me: { id: string; role: string } | undefined): boolean =>
  !!s && !s.closed && !!me && (s.host.id === me.id || me.role === 'mentor' || me.role === 'admin')

export const studentsWatching = (s: LiveRoomState): number => s.viewers.filter((v) => v.role === 'student').length

export const writerName = (s: LiveRoomState): string => {
  if (!s.writerId) return ''
  if (s.writerId === s.host.id) return s.host.name
  return s.viewers.find((v) => v.id === s.writerId)?.name ?? ''
}

/**
 * Applique un événement à l'état local. Le rédacteur ignore l'écho de ses propres frappes
 * (il garde ce qu'il tape) mais adopte la version du serveur.
 */
export function reduce(state: LiveRoomState | null, event: LiveEvent, me: string | undefined): LiveRoomState | null {
  if (event.type === 'state') return event.room
  if (!state) return state
  switch (event.type) {
    case 'update':
      return event.by === me ? { ...state, version: event.version } : { ...state, code: event.code, version: event.version }
    case 'writer':
      return { ...state, writerId: event.writerId, version: event.version }
    case 'viewers':
      return { ...state, viewers: event.viewers, writerId: event.writerId }
    case 'running':
      return { ...state, runningBy: event.by }
    case 'run':
      return { ...state, lastRun: event.run, runningBy: null }
    case 'closed':
      return { ...state, closed: true }
    case 'error':
      return state
  }
}
