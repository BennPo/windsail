import { describe, expect, it } from 'vitest'
import { keySteerStep } from './steer'

describe('keySteerStep', () => {
  it('turns the target 60 degrees for one real second of a held key', () => {
    expect(keySteerStep(false, 1)).toBeCloseTo(60, 6)
  })
  it('turns 15 degrees per real second with Shift', () => {
    expect(keySteerStep(true, 1)).toBeCloseTo(15, 6)
  })
  it('is proportional to the real time held', () => {
    expect(keySteerStep(false, 0.5)).toBeCloseTo(30, 6)
    expect(keySteerStep(true, 0.5)).toBeCloseTo(7.5, 6)
  })
})
