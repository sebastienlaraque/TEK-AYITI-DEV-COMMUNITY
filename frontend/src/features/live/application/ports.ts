import type { LiveCommand, LiveEvent, LiveRoomState, LiveRoomSummary } from '../domain/live'

export interface LiveRepository {
  list(): Promise<LiveRoomSummary[]>
  start(title: string): Promise<LiveRoomState>
  close(roomId: string): Promise<void>
}

export type ConnectionStatus = 'connecting' | 'open' | 'reconnecting' | 'closed' | 'refused'

export interface LiveConnection {
  send(command: LiveCommand): void
  close(): void
}

/** Ouvre le canal temps réel d'une salle ; rappelle `onEvent` pour chaque événement reçu. */
export type LiveConnector = (
  roomId: string,
  handlers: { onEvent: (e: LiveEvent) => void; onStatus: (s: ConnectionStatus) => void },
) => LiveConnection

/** Exécute un script Python dans le navigateur (Pyodide) et renvoie sa sortie. */
export interface ScriptRunner {
  runScript(code: string): Promise<{ output: string; ok: boolean }>
}
