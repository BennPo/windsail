import { describe, expect, it } from 'vitest'
import { keySteerStep, STEER_RATE } from './steer'

describe('keySteerStep', () => {
  it('turns the target by the same amount of game time whatever the time speed', () => {
    // Holding a key for one second of game time moves the target by the same angle at every speed.
    for (const scale of [1, 10, 60, 300]) {
      const realSeconds = 1 / scale
      expect(keySteerStep(scale, false, realSeconds)).toBeCloseTo(STEER_RATE, 6)
    }
  })
  it('is a quarter as fast with Shift', () => {
    expect(keySteerStep(10, true, 0.1)).toBeCloseTo(STEER_RATE / 4, 6)
  })
  it('keeps up with the boat, which turns 6 degrees a game second', () => {
    expect(STEER_RATE).toBeGreaterThanOrEqual(6)
  })
})
