import type { FeatureCollection } from 'geojson'
import { describe, expect, it } from 'vitest'
import { coastLines, onTileEdge, type Coord } from './coast'
import { buoyRings, ring } from './rings'
import { EDGE_BAND, edgeAlpha, MIN_SPAN, WIND_MAX, windColour, windRange } from './windShading'

describe('edgeAlpha', () => {
  const n = 48
  it('is fully opaque in the middle of the grid', () => {
    expect(edgeAlpha(24, 24, n, n, EDGE_BAND)).toBe(1)
    expect(edgeAlpha(12, 30, n, n, EDGE_BAND)).toBe(1)
  })
  it('is clear on the outermost cells', () => {
    for (let i = 0; i < n; i++) {
      expect(edgeAlpha(0, i, n, n, EDGE_BAND)).toBe(0)
      expect(edgeAlpha(n - 1, i, n, n, EDGE_BAND)).toBe(0)
      expect(edgeAlpha(i, 0, n, n, EDGE_BAND)).toBe(0)
      expect(edgeAlpha(i, n - 1, n, n, EDGE_BAND)).toBe(0)
    }
  })
  it('rises inward from the edge, strictly within the band', () => {
    const across = Array.from({ length: n / 2 }, (_, i) => edgeAlpha(i, 24, n, n, EDGE_BAND))
    for (let i = 1; i < across.length; i++) expect(across[i]).toBeGreaterThanOrEqual(across[i - 1])
    expect(across[1]).toBeGreaterThan(0)
    expect(across[3]).toBeGreaterThan(across[2])
    expect(across[3]).toBeLessThan(1)
  })
  it('is the same from every side', () => {
    for (let i = 0; i < n; i++) {
      expect(edgeAlpha(i, 20, n, n, EDGE_BAND)).toBeCloseTo(edgeAlpha(n - 1 - i, 20, n, n, EDGE_BAND), 12)
      expect(edgeAlpha(20, i, n, n, EDGE_BAND)).toBeCloseTo(edgeAlpha(i, 20, n, n, EDGE_BAND), 12)
    }
  })
  it('fades a corner more than the middle of a side', () => {
    expect(edgeAlpha(3, 3, n, n, EDGE_BAND)).toBeLessThan(edgeAlpha(3, 24, n, n, EDGE_BAND))
  })
})

describe('windColour', () => {
  it('is pale in a calm and deep navy in a gale', () => {
    expect(windColour(0)).toEqual([215, 238, 250])
    expect(windColour(30)).toEqual([10, 47, 95])
  })
  it('stays at the ends beyond the scale', () => {
    expect(windColour(-5)).toEqual(windColour(0))
    expect(windColour(80)).toEqual(windColour(WIND_MAX))
  })
  it('is exact at a stop and halfway between two stops', () => {
    expect(windColour(10)).toEqual([111, 187, 230])
    expect(windColour(12.5)).toEqual([85, 167, 220])     // midway between the 10 and 15 kn colours
  })
  it('gets darker as the wind rises', () => {
    const brightness = (kn: number) => windColour(kn).reduce((a, b) => a + b)
    for (let kn = 1; kn <= 30; kn++) expect(brightness(kn)).toBeLessThan(brightness(kn - 1))
  })
})

describe('windRange', () => {
  it('spans the speeds in the area, rounded out to whole knots', () => {
    expect(windRange([6.2, 9.1, 11.7, 14.4, 12.0])).toEqual({ lo: 6, hi: 15 })
  })
  it('never shows less than the minimum span, centred on the wind', () => {
    const { lo, hi } = windRange([10.0, 10.4, 9.8])
    expect(hi - lo).toBe(MIN_SPAN)
    expect(lo).toBeLessThan(10)
    expect(hi).toBeGreaterThan(10.4)
  })
  it('does not go below calm', () => {
    expect(windRange([0.5, 1.0]).lo).toBe(0)
  })
  it('makes a 2 to 3 knot difference a big step in colour', () => {
    const { lo, hi } = windRange([8, 9, 10, 11])
    const a = windColour(8, lo, hi), b = windColour(11, lo, hi)
    const gap = Math.abs(a.reduce((x, y) => x + y) - b.reduce((x, y) => x + y))
    expect(gap).toBeGreaterThan(80)                              // out of a possible ~550
  })
})

describe('windColour over a range', () => {
  it('puts the range ends at the palest and the deepest colour', () => {
    expect(windColour(8, 8, 14)).toEqual(windColour(0))
    expect(windColour(14, 8, 14)).toEqual(windColour(WIND_MAX))
    expect(windColour(20, 8, 14)).toEqual(windColour(WIND_MAX))
  })
})

describe('onTileEdge', () => {
  it('is true for a segment lying along a whole-degree line', () => {
    expect(onTileEdge([-3, 50.2], [-3, 50.7])).toBe(true)      // along the -3 meridian
    expect(onTileEdge([-3.4, 51], [-3.9, 51])).toBe(true)      // along the 51 parallel
  })
  it('is false for a coast that merely touches a whole-degree line', () => {
    expect(onTileEdge([-3, 50.2], [-2.9, 50.7])).toBe(false)
    expect(onTileEdge([-3.2, 50.5], [-3.3, 50.5])).toBe(false)  // along 50.5, not a whole degree
  })
})

describe('coastLines', () => {
  const square: FeatureCollection = {
    type: 'FeatureCollection',
    features: [{ type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [[[-4, 50], [-3, 50], [-3, 50.5], [-4, 50.5], [-4, 50]]] } }],
  }
  const lines = (fc: FeatureCollection) => (fc.features[0].geometry as unknown as { coordinates: Coord[][] }).coordinates

  it('keeps every edge when none is a clip edge', () => {
    const all = lines(coastLines(square, () => false))
    expect(all).toHaveLength(1)
    expect(all[0]).toHaveLength(5)                              // the whole closed outline
  })
  it('leaves out clip edges and keeps the real coast', () => {
    // The tile's west, south and east sides lie on whole-degree lines; only the north side (lat 50.5) is coast.
    const coast = lines(coastLines(square, onTileEdge))
    expect(coast).toEqual([[[-3, 50.5], [-4, 50.5]]])
  })
  it('gives no lines for land that is all clip edge', () => {
    expect(lines(coastLines(square, () => true))).toEqual([])
  })
})

describe('ring', () => {
  const centre = { lat: 50, lon: -3 }
  const nm = (a: number[], b: number[]) => {
    const dLat = (a[1] - b[1]) * 60, dLon = (a[0] - b[0]) * 60 * Math.cos((50 * Math.PI) / 180)
    return Math.hypot(dLat, dLon)
  }

  it('is closed, with every corner one radius from the centre', () => {
    const [outline] = ring(centre, 0.015).geometry.coordinates
    expect(outline[0]).toEqual(outline[outline.length - 1])
    for (const corner of outline) expect(nm(corner, [centre.lon, centre.lat])).toBeCloseTo(0.015, 4)
  })
  it('makes one ring per buoy', () => {
    expect(buoyRings([centre, { lat: 50.1, lon: -3 }], 0.015).features).toHaveLength(2)
  })
})
