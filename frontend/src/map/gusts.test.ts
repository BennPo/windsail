import type { Polygon } from 'geojson'
import { describe, expect, it } from 'vitest'
import { gustFeatures } from './gusts'
import { windColour } from './windShading'

const RANGE = { lo: 5, hi: 20 }
const gust = (kn: number, lat = 50.4, lon = -3.5) => ({ lat, lon, radius_nm: 0.1, kn })

/** The distance in nautical miles from a ring's first point to the gust centre (the ring's first point is due north). */
const radiusOf = (geometry: Polygon, lat: number) => (geometry.coordinates[0][0][1] - lat) * 60

describe('gustFeatures', () => {
  it('draws each gust as three soft rings, at its full, two-thirds and one-third radius', () => {
    const { features } = gustFeatures([gust(14)], RANGE)
    expect(features).toHaveLength(3)
    const radii = features.map((f) => radiusOf(f.geometry, 50.4))
    expect(radii[0]).toBeCloseTo(0.1, 6)
    expect(radii[1]).toBeCloseTo(0.066, 6)
    expect(radii[2]).toBeCloseTo(0.033, 6)
    for (const f of features) expect(f.properties.opacity).toBe(0.25)
  })

  it('colours a gust in the wind colour for its speed, on the range the sea is shaded with', () => {
    const [r, g, b] = windColour(14, RANGE.lo, RANGE.hi)
    for (const f of gustFeatures([gust(14)], RANGE).features) expect(f.properties.colour).toBe(`rgb(${r}, ${g}, ${b})`)
  })

  it('draws a stronger gust darker', () => {
    const brightness = (kn: number) => {
      const [r, g, b] = gustFeatures([gust(kn)], RANGE).features[0].properties.colour.match(/\d+/g)!.map(Number)
      return r + g + b
    }
    expect(brightness(18)).toBeLessThan(brightness(12))
  })

  it('draws every gust it is given, and nothing for none', () => {
    expect(gustFeatures([gust(12), gust(16, 50.3)], RANGE).features).toHaveLength(6)
    expect(gustFeatures([], RANGE).features).toHaveLength(0)
  })

  it('fades gusts out towards the edge of the race area, like the wind shading', () => {
    const bbox: [number, number, number, number] = [50.0, -4.0, 51.0, -3.0]
    const middle = gustFeatures([gust(14, 50.5, -3.5)], RANGE, bbox).features[0].properties.opacity
    const edge = gustFeatures([gust(14, 50.5, -3.0)], RANGE, bbox).features[0].properties.opacity
    const near = gustFeatures([gust(14, 50.5, -3.07)], RANGE, bbox).features[0].properties.opacity
    expect(middle).toBe(0.25)
    expect(edge).toBe(0)
    expect(near).toBeGreaterThan(0)
    expect(near).toBeLessThan(0.25)
  })
})
