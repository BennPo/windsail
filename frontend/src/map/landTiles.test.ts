import { describe, expect, it } from 'vitest'
import { tilesForView } from './landTiles'

describe('tilesForView', () => {
  it('gives the one tile a view inside it lies in', () => {
    expect(tilesForView({ south: 50.2, west: 3.1, north: 50.6, east: 3.7 }, 16)).toEqual([[50, 3]])
  })
  it('gives four tiles for a view across a tile corner', () => {
    expect(tilesForView({ south: 50.8, west: 1.5, north: 51.2, east: 2.5 }, 16))
      .toEqual([[50, 1], [50, 2], [51, 1], [51, 2]])
  })
  it('rounds negative longitudes down, not toward zero', () => {
    expect(tilesForView({ south: 50.3, west: -3.6, north: 50.5, east: -3.2 }, 16)).toEqual([[50, -4]])
    expect(tilesForView({ south: 50.3, west: -0.4, north: 50.5, east: 0.3 }, 16)).toEqual([[50, -1], [50, 0]])
  })
  it('gives null when the view covers more tiles than allowed', () => {
    expect(tilesForView({ south: 50.5, west: -5.5, north: 54.5, east: -1.5 }, 16)).toBeNull()   // 5 x 5 tiles
    expect(tilesForView({ south: 50.5, west: -4.5, north: 53.5, east: -1.5 }, 16)).toHaveLength(16)
  })
})
