/** Degrees per second of GAME time that holding an arrow key turns the steering target (the boat itself turns 6). */
export const STEER_RATE = 12

/**
 * How far to move the steering target for `realSeconds` of a key held down. The rate is per second of game time,
 * so at ×60 a held key turns the target 60 times as fast as it does on the clock: the player can ask for turns as
 * quickly as the computer boat makes them. Shift is fine steering.
 */
export function keySteerStep(timeScale: number, fine: boolean, realSeconds: number): number {
  return STEER_RATE * (fine ? 0.25 : 1) * timeScale * realSeconds
}
