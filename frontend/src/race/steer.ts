/** Degrees per REAL second that holding an arrow key turns the steering target. */
export const STEER_RATE = 60

/**
 * How far to move the steering target for `realSeconds` of a key held down. The rate is per real second and is the
 * same at every time speed, on purpose: scaling it with the time speed made the target spin out of control at ×60
 * and above (task A1). Shift is fine steering.
 */
export function keySteerStep(fine: boolean, realSeconds: number): number {
  return STEER_RATE * (fine ? 0.25 : 1) * realSeconds
}
