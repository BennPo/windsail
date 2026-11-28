import { describe, expect, it } from 'vitest'
import { clock, compassPoint, degrees3, turn } from './format'

describe('clock', () => {
  it('writes h:mm:ss', () => {
    expect(clock(0)).toBe('0:00:00')
    expect(clock(59)).toBe('0:00:59')
    expect(clock(3661)).toBe('1:01:01')
    expect(clock(10 * 3600 + 5)).toBe('10:00:05')
  })
  it('floors fractions and never goes negative', () => {
    expect(clock(61.9)).toBe('0:01:01')
    expect(clock(-5)).toBe('0:00:00')
  })
})

describe('compassPoint', () => {
  it.each([[0, 'N'], [90, 'E'], [180, 'S'], [270, 'W'], [225, 'SW'], [292.5, 'WNW'], [359, 'N'], [360, 'N'], [-90, 'W']])(
    '%d degrees is %s', (deg, point) => expect(compassPoint(deg)).toBe(point))
})

describe('degrees3', () => {
  it('pads to three digits and wraps', () => {
    expect(degrees3(5)).toBe('005°')
    expect(degrees3(359.6)).toBe('000°')
    expect(degrees3(-10)).toBe('350°')
    expect(degrees3(215)).toBe('215°')
  })
})

describe('turn', () => {
  it('is the signed shortest turn', () => {
    expect(turn(350, 10)).toBe(20)
    expect(turn(10, 350)).toBe(-20)
    expect(turn(0, 90)).toBe(90)
    expect(turn(90, 90)).toBe(0)
    expect(turn(270, 90)).toBe(-180)
  })
})
