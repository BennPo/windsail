import type * as maplibregl from 'maplibre-gl'
import type { WindGrid } from '../api/types'

/** Wind speed (knots) to sea colour: pale for a calm, deep navy for a gale. Fixed, so every race reads the same. */
export const WIND_RAMP: [number, [number, number, number]][] = [
  [0, [215, 238, 250]], [5, [169, 219, 242]], [10, [111, 187, 230]], [15, [58, 147, 210]],
  [20, [31, 105, 173]], [25, [18, 69, 127]], [30, [10, 47, 95]],
]
export const WIND_MAX = 30

export function windColour(kn: number): [number, number, number] {
  const v = Math.max(0, Math.min(WIND_MAX, kn))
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

const BLANK = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7'   // a 1 x 1 transparent picture

/** The sea shaded by wind speed: a picture laid over the race area, under the land. */
export class WindShading {
  private map: maplibregl.Map

  constructor(map: maplibregl.Map, bbox: [number, number, number, number], beforeLayer?: string) {
    this.map = map
    const [south, west, north, east] = bbox
    map.addSource('wind', { type: 'image', url: BLANK, coordinates: [[west, north], [east, north], [east, south], [west, south]] })
    map.addLayer({ id: 'wind', type: 'raster', source: 'wind', paint: { 'raster-opacity': 0.92, 'raster-fade-duration': 0, 'raster-resampling': 'linear' } }, beforeLayer)
  }

  /** Paint a grid (northern row first) as one pixel per grid cell; the map smooths it when drawing. */
  update(grid: WindGrid) {
    const canvas = document.createElement('canvas')
    canvas.width = grid.nx
    canvas.height = grid.ny
    const context = canvas.getContext('2d')!
    const image = context.createImageData(grid.nx, grid.ny)
    grid.speed.forEach((kn, i) => {
      const [r, g, b] = windColour(kn)
      image.data.set([r, g, b, 255], i * 4)
    })
    context.putImageData(image, 0, 0)
    const source = this.map.getSource('wind') as maplibregl.ImageSource | undefined
    source?.updateImage({ url: canvas.toDataURL() })
  }
}
