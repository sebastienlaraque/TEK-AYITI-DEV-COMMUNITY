import type { LiveConnector } from '../application/ports'
import { toEvent } from './dto'

const RETRY_MS = [1000, 2000, 5000, 10_000]
const REFUSED = new Set([1008, 4401, 4404]) // non authentifié, salle introuvable : inutile de réessayer

/** WebSocket même origine (cookies HttpOnly envoyés par le navigateur), reconnexion automatique. */
export const wsLiveConnector: LiveConnector = (roomId, { onEvent, onStatus }) => {
  const url = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/live/${roomId}/`
  let socket: WebSocket | null = null
  let attempt = 0
  let stopped = false
  let timer: ReturnType<typeof setTimeout> | undefined

  const open = () => {
    onStatus(attempt === 0 ? 'connecting' : 'reconnecting')
    const ws = new WebSocket(url)
    socket = ws
    ws.onopen = () => {
      attempt = 0
      onStatus('open')
    }
    ws.onmessage = (m) => {
      let data: unknown
      try {
        data = JSON.parse(String(m.data))
      } catch {
        return
      }
      const e = toEvent(data)
      if (!e) return
      onEvent(e)
      if (e.type === 'closed') stopped = true
    }
    ws.onclose = (c) => {
      if (stopped) return onStatus('closed')
      // Fermeture avant ouverture (403 du serveur : non connecté ou salle fermée) ou code explicite.
      if (REFUSED.has(c.code) || (c.code === 1006 && attempt >= RETRY_MS.length)) {
        stopped = true
        return onStatus('refused')
      }
      timer = setTimeout(open, RETRY_MS[Math.min(attempt, RETRY_MS.length - 1)])
      attempt += 1
    }
  }
  open()

  return {
    send: (command) => {
      if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(command))
    },
    close: () => {
      stopped = true
      clearTimeout(timer)
      socket?.close()
    },
  }
}
