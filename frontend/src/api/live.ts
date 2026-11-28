import type { RaceState, Results } from './types'

export type LiveMessage =
  | RaceState
  | ({ type: 'finished' } & Results)
  | { type: 'error'; message: string }

export const SPEEDS = [1, 10, 60, 300] as const
export type Speed = (typeof SPEEDS)[number]

/** The live race connection: the server paces the race and pushes state; the client sends controls. */
export class LiveRace {
  private socket: WebSocket
  private open = false

  constructor(raceId: string, onMessage: (message: LiveMessage) => void, onClose: (code: number) => void) {
    const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
    this.socket = new WebSocket(`${scheme}://${location.host}/api/races/${raceId}/live`)
    this.socket.onopen = () => { this.open = true }
    this.socket.onmessage = (event) => onMessage(JSON.parse(event.data) as LiveMessage)
    this.socket.onclose = (event) => { this.open = false; onClose(event.code) }
  }

  private send(message: object) {
    if (this.open) this.socket.send(JSON.stringify(message))
  }

  heading(deg: number) { this.send({ type: 'heading', deg }) }
  speed(scale: Speed) { this.send({ type: 'speed', scale }) }
  pause() { this.send({ type: 'pause' }) }
  resume() { this.send({ type: 'resume' }) }
  end() { this.send({ type: 'end' }) }
  close() { this.onMessageDetach(); this.socket.close() }

  private onMessageDetach() { this.socket.onmessage = null; this.socket.onclose = null }
}
