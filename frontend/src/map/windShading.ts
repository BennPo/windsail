import type * as maplibregl from 'maplibre-gl'
import type { WindGrid } from '../api/types'

/** The sea palette, pale to deep navy, laid over the wind range in the race area (see windRange). */
export const WIND_RAMP: [number, [number, number, number]][] = [
  [0, [215, 238, 250]], [5, [169, 219, 242]], [10, [111, 187, 230]], [15, [58, 147, 210]],
  [20, [31, 105, 173]], [25, [18, 69, 127]], [30, [10, 47, 95]],
]
export const WIND_MAX = 30

/** The smallest range of wind the shading stretches over, so a near-uniform wind is not blown up into stripes. */
export const MIN_SPAN = 6

/** The wind range to colour a race area with: what is in it, rounded out to whole knots, at least MIN_SPAN wide. */
export function windRange(speeds: number[]): { lo: number; hi: number } {
  let lo = Math.floor(Math.min(...speeds)), hi = Math.ceil(Math.max(...speeds))
  if (hi - lo < MIN_SPAN) {
    const mid = (Math.min(...speeds) + Math.max(...speeds)) / 2
    lo = Math.floor(mid - MIN_SPAN / 2)
    hi = lo + MIN_SPAN
  }
  if (lo < 0) { hi -= lo; lo = 0 }
  return { lo, hi }
}

/** The colour for a speed. With a range, lo is the palest colour and hi the deepest; without, the fixed 0 to 30 scale. */
export function windColour(kn: number, lo = 0, hi = WIND_MAX): [number, number, number] {
  const v = Math.max(0, Math.min(WIND_MAX, ((kn - lo) / (hi - lo)) * WIND_MAX))
  for (let i = 1; i < WIND_RAMP.length; i++) {
    const [x1, c1] = WIND_RAMP[i]
    if (v <= x1) {
      const [x0, c0] = WIND_RAMP[i - 1]
      const t = (v - x0) / (x1 - x0)
      return [0, 1, 2].map((k) => Math.round(c0[k] + (c1[k] - c0[k]) * t)) as [number, number, number]
    }
  }
  return WIND_RAMP[WIND_RAMP.length - 1][1]
}

/** How much of the grid, on each side, the wind colour and the streaks fade out over towards the edge of the race area. */
export const EDGE_BAND = 0.15

const smoothstep = (t: number) => { const x = Math.max(0, Math.min(1, t)); return x * x * (3 - 2 * x) }

/**
 * How opaque to draw the wind at grid position (ix, iy) of an nx by ny grid (fractions allowed): 1 inside,
 * easing to 0 on the outermost cells over the outer `band` of the grid on each side.
 */
export function edgeAlpha(ix: number, iy: number, nx: number, ny: number, band: number): number {
  const fade = (i: number, n: number) => smoothstep(Math.min(i, n - 1 - i) / (band * (n - 1)))
  return fade(ix, nx) * fade(iy, ny)
}

const BLANK ='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'   // a 1 x 1 transparent picture

/** The sea shaded by wind speed: a picture laid over the race area, under the land. */
export class WindShading {
  private map: maplibregl.Map

  constructor(map: maplibregl.Map, bbox: [number, number, number, number], beforeLayer?: string) {
    this.map = map
    const [south, west, north, east] = bbox
    map.addSource('wind', { type: 'image', url: BLANK, coordinates: [[west, north], [east, north], [east, south], [west, south]] })
    map.addLayer({ id: 'wind', type: 'raster', source: 'wind', paint: { 'raster-opacity': 0.92, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, beforeLayer)
  }

  /**
   * Paint a grid (northern row first) as one pixel per grid cell, stretching the colours over its own range of wind
   * and fading them out towards the edge (see edgeAlpha). Returns that range.
   */
  update(grid: WindGrid): { lo: number; hi: number } {
    const range = windRange(grid.speed)
    const canvas = document.createElement('canvas')
    canvas.width = grid.nx
    canvas.height = grid.ny
    const context = canvas.getContext('2d')!
    const image = context.createImageData(grid.nx, grid.ny)
    grid.speed.forEach((kn, i) => {
      const [r, g, b] = windColour(kn, range.lo, range.hi)
      const alpha = edgeAlpha(i % grid.nx, Math.floor(i / grid.nx), grid.nx, grid.ny, EDGE_BAND)
      image.data.set([r, g, b, Math.round(alpha * 255)], i * 4)
    })
    context.putImageData(image, 0, 0)
    const source = this.map.getSource('wind') as maplibregl.ImageSource | undefined
    source?.updateImage({ url: canvas.toDataURL() })
    return range
  }
}
