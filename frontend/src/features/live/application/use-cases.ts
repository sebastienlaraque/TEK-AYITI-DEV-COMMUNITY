import type { LiveConnector, LiveRepository, ScriptRunner } from './ports'

export function makeLiveUseCases(repo: LiveRepository, connect: LiveConnector, runner: ScriptRunner) {
  return {
    rooms: () => repo.list(),
    start: (title: string) => repo.start(title.trim()),
    close: (roomId: string) => repo.close(roomId),
    connect,
    run: (code: string) => runner.runScript(code),
  }
}

export type LiveUseCases = ReturnType<typeof makeLiveUseCases>
