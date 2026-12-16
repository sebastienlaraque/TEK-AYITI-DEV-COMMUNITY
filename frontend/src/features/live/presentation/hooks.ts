import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'

import { useDependencies } from '@/app/dependencies-context'

import type { ConnectionStatus, LiveConnection } from '../application/ports'
import { canWrite, reduce, type LiveRoomState } from '../domain/live'

const ROOMS = ['live', 'rooms'] as const
const EDIT_DEBOUNCE_MS = 150

export function useLiveRooms() {
  const { live } = useDependencies()
  return useQuery({ queryKey: ROOMS, queryFn: () => live.rooms(), refetchInterval: 15_000 })
}

export function useStartLiveRoom() {
  const { live } = useDependencies()
  const qc = useQueryClient()
  return useMutation({ mutationFn: (title: string) => live.start(title), onSuccess: () => qc.invalidateQueries({ queryKey: ROOMS }) })
}

export function useCloseLiveRoom() {
  const { live } = useDependencies()
  const qc = useQueryClient()
  return useMutation({ mutationFn: (roomId: string) => live.close(roomId), onSuccess: () => qc.invalidateQueries({ queryKey: ROOMS }) })
}

/**
 * Salle de live coding en temps réel : état partagé, frappe du rédacteur envoyée (anti-rebond),
 * passage de main, exécution Pyodide locale puis diffusion de la sortie à la classe.
 */
export function useLiveRoom(roomId: string, me: string | undefined) {
  const { live } = useDependencies()
  const [room, setRoom] = useState<LiveRoomState | null>(null)
  const [status, setStatus] = useState<ConnectionStatus>('connecting')
  const [error, setError] = useState<string | null>(null)
  // Valeur donnée à l'éditeur : change seulement quand le code vient d'ailleurs (arrivée, autre rédacteur).
  // Les frappes locales ne la modifient pas, sinon l'éditeur se réécrit pendant la frappe et perd des caractères.
  const [editorValue, setEditorValue] = useState('')
  const conn = useRef<LiveConnection | null>(null)
  const version = useRef(0)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)
  const pending = useRef<string | null>(null)

  useEffect(() => {
    const c = live.connect(roomId, {
      onStatus: setStatus,
      onEvent: (e) => {
        if (e.type === 'error') return setError(e.message)
        if (e.type === 'state') setEditorValue(e.room.code)
        if (e.type === 'update' && e.by !== me) setEditorValue(e.code)
        if (e.type === 'state' || e.type === 'writer' || (e.type === 'update' && e.by !== me)) {
          version.current = e.type === 'state' ? e.room.version : e.version
        } else if (e.type === 'update') {
          version.current = Math.max(version.current, e.version)
        }
        setRoom((s) => reduce(s, e, me))
      },
    })
    conn.current = c
    return () => {
      clearTimeout(timer.current)
      c.close()
      conn.current = null
    }
  }, [live, roomId, me])

  const flush = useCallback(() => {
    if (pending.current === null) return
    conn.current?.send({ op: 'edit', code: pending.current, version: version.current })
    version.current += 1 // un seul rédacteur : la version serveur suivra
    pending.current = null
  }, [])

  // Monaco signale aussi les changements venus du serveur : seul le rédacteur envoie, et seulement un vrai changement.
  const latest = useRef<LiveRoomState | null>(null)
  useEffect(() => {
    latest.current = room
  }, [room])
  const edit = useCallback((code: string) => {
    const current = latest.current
    if (!canWrite(current, me) || current?.code === code) return
    setRoom((s) => (s ? { ...s, code } : s))
    pending.current = code
    clearTimeout(timer.current)
    timer.current = setTimeout(flush, EDIT_DEBOUNCE_MS)
  }, [flush, me])

  const passTo = useCallback((userId: string) => conn.current?.send({ op: 'pass', user_id: userId }), [])
  const release = useCallback(() => conn.current?.send({ op: 'release' }), [])

  const [running, setRunning] = useState(false)
  const run = useCallback(async () => {
    if (!room || !canWrite(room, me)) return
    clearTimeout(timer.current)
    flush()
    setRunning(true)
    conn.current?.send({ op: 'running' })
    try {
      const result = await live.run(room.code)
      conn.current?.send({ op: 'run', output: result.output, ok: result.ok })
    } finally {
      setRunning(false)
    }
  }, [live, room, me, flush])

  return { room, editorValue, status, error, clearError: () => setError(null), edit, passTo, release, run, running, canWrite: canWrite(room, me) }
}
