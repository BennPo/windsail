import type { FeatureCollection, Polygon } from 'geojson'
import type { BBox, Gust } from '../api/types'
import { ring } from './rings'
import { EDGE_BAND, edgeAlpha, windColour } from './windShading'

/** Each gust is drawn as rings of these fractions of its radius, stacked so the centre is darkest and the edge soft. */
export const GUST_RINGS = [1, 0.66, 0.33]
export const GUST_RING_OPACITY = 0.25

export interface GustProps { colour: string; opacity: number }

/**
 * Gust patches as soft blobs in the sea's wind colours: each ring is coloured for the gust's wind speed on the range
 * the sea is shaded with. With the race area's bbox, gusts fade out towards its edge, as the wind shading does.
 */
export function gustFeatures(gusts: Gust[], range: { lo: number; hi: number }, bbox?: BBox): FeatureCollection<Polygon, GustProps> {
  return {
    type: 'FeatureCollection',
    features: gusts.flatMap((g) => {
      const [r, gr, b] = windColour(g.kn, range.lo, range.hi)
      const colour = `rgb(${r}, ${gr}, ${b})`
      const opacity = GUST_RING_OPACITY * (bbox ? edgeFade(g, bbox) : 1)
      return GUST_RINGS.map((k) => ({ ...ring(g, g.radius_nm * k, 24), properties: { colour, opacity } }))
    }),
  }
}

/** How visible the wind shading is at a point of the race area (edgeAlpha on the area as a 2 x 2 grid of fractions). */
function edgeFade(p: { lat: number; lon: number }, [south, west, north, east]: BBox): number {
  return edgeAlpha((p.lon - west) / (east - west), (north - p.lat) / (north - south), 2, 2, EDGE_BAND)
}
