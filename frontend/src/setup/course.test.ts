import { describe, expect, it } from 'vitest'
import { blank, inUk, MAX_COURSE_DEG, MIN_LEG_NM, place, problem, spread, toDraft, toPoint, type Course } from './course'

const course = (start: [number, number] | null, marks: ([number, number] | null)[] = []): Course => ({
  start: start ? toDraft({ lat: start[0], lon: start[1] }) : blank(),
  marks: marks.map((m) => (m ? toDraft({ lat: m[0], lon: m[1] }) : blank())),
})

describe('toPoint', () => {
  it('reads numbers typed as text', () => {
    expect(toPoint({ lat: '50.44', lon: '-3.52' })).toEqual({ lat: 50.44, lon: -3.52 })
  })
  it('is null while empty, half-typed, not a number or out of range', () => {
    expect(toPoint(blank())).toBeNull()
    expect(toPoint({ lat: '50.', lon: '' })).toBeNull()
    expect(toPoint({ lat: 'north', lon: '1' })).toBeNull()
    expect(toPoint({ lat: '91', lon: '0' })).toBeNull()
    expect(toPoint({ lat: '0', lon: '-181' })).toBeNull()
  })
  it('keeps five decimals when a point comes from a click', () => {
    expect(toDraft({ lat: 50.123456789, lon: -3.5 })).toEqual({ lat: '50.12346', lon: '-3.50000' })
  })
})

describe('place: where the next click goes', () => {
  it('sets the start first', () => {
    expect(toPoint(place(course(null), { lat: 50, lon: -3 }).start)).toEqual({ lat: 50, lon: -3 })
  })
  it('then adds buoys in order', () => {
    let c = place(course(null), { lat: 50, lon: -3 })
    c = place(c, { lat: 50.1, lon: -3 })
    c = place(c, { lat: 50.2, lon: -3 })
    expect(c.marks.map((m) => toPoint(m)?.lat)).toEqual([50.1, 50.2])
  })
  it('fills the first empty buoy row before adding a new one', () => {
    const c = place(course([50, -3], [[50.1, -3], null, null]), { lat: 50.5, lon: -3 })
    expect(c.marks.map((m) => toPoint(m)?.lat)).toEqual([50.1, 50.5, undefined])
  })
  it('refills the start if it was cleared', () => {
    const c = place(course(null, [[50.1, -3]]), { lat: 50, lon: -3 })
    expect(toPoint(c.start)?.lat).toBe(50)
    expect(c.marks).toHaveLength(1)
  })
})

describe('the UK limit', () => {
  it('knows the box: latitude 49 to 61, longitude -11 to 2.5', () => {
    expect(inUk({ lat: 50.4, lon: -3.5 })).toBe(true)
    expect(inUk({ lat: 49, lon: -11 })).toBe(true)
    expect(inUk({ lat: 48.9, lon: -3 })).toBe(false)
    expect(inUk({ lat: 61.1, lon: -3 })).toBe(false)
    expect(inUk({ lat: 55, lon: 2.6 })).toBe(false)
    expect(inUk({ lat: 55, lon: -11.1 })).toBe(false)
  })
  it('ignores a click outside it', () => {
    const c = course(null)
    expect(place(c, { lat: 40, lon: -3 })).toBe(c)
    expect(toPoint(place(c, { lat: 50, lon: -3 }).start)).toEqual({ lat: 50, lon: -3 })
  })
  it('asks for a point typed outside it to be moved', () => {
    expect(problem(course([40, -3], [[40.1, -3]]), {})).toMatch(/outside the UK/i)
    expect(problem(course([50, -3], [[50.1, 5]]), {})).toMatch(/outside the UK/i)
  })
})

describe('problem: why a course cannot start yet', () => {
  const sea = {}
  it('asks for a start, then a buoy', () => {
    expect(problem(course(null), sea)).toMatch(/place the start/i)
    expect(problem(course([50, -3]), sea)).toMatch(/at least one buoy/i)
  })
  it('wants every buoy placed', () => {
    expect(problem(course([50, -3], [[50.1, -3], null]), sea)).toMatch(/every buoy/i)
  })
  it('refuses points on land', () => {
    expect(problem(course([50, -3], [[50.1, -3]]), { m0: true })).toMatch(/on land/i)
    expect(problem(course([50, -3], [[50.1, -3]]), { start: false, m0: false })).toBeNull()
  })
  it('refuses a course wider than the limit, in either direction', () => {
    expect(problem(course([50, -3], [[50 + MAX_COURSE_DEG + 0.1, -3]]), sea)).toMatch(/too large/i)
    expect(problem(course([50, -3], [[50, -3 + MAX_COURSE_DEG + 0.1]]), sea)).toMatch(/too large/i)
    expect(problem(course([50, -3], [[50 + MAX_COURSE_DEG, -3]]), sea)).toBeNull()
  })
  it('refuses a buoy too close to the point before it, naming the minimum', () => {
    expect(problem(course([50, -3], [[50.0005, -3]]), sea)).toMatch(/too close/i)           // about 0.03 nm
    expect(problem(course([50, -3], [[50.1, -3], [50.1, -3.0005]]), sea)).toMatch(/too close/i)
    expect(problem(course([50, -3], [[50 + (MIN_LEG_NM * 0.9) / 60, -3]]), sea)).toMatch(/0\.06 nautical/)
    expect(problem(course([50, -3], [[50 + (MIN_LEG_NM * 1.1) / 60, -3]]), sea)).toBeNull()
  })
  it('accepts a good course', () => {
    expect(problem(course([50.44, -3.52], [[50.35, -3.45], [50.45, -3.5]]), sea)).toBeNull()
  })
})

describe('spread', () => {
  it('is the larger of the north-south and east-west extent', () => {
    expect(spread([{ lat: 50, lon: -3 }, { lat: 50.5, lon: -2.9 }])).toBeCloseTo(0.5)
    expect(spread([{ lat: 50, lon: -3 }])).toBe(0)
  })
})
