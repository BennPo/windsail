import type { Feature, FeatureCollection, Polygon } from 'geojson'
import type { Point } from '../api/types'

const NM_PER_DEG = 60

/** A circle of the given radius (nautical miles) around a point, as a GeoJSON polygon of `steps` sides. */
export function ring(centre: Point, radiusNm: number, steps = 32): Feature<Polygon> {
  const dLat = radiusNm / NM_PER_DEG
  const dLon = dLat / Math.cos((centre.lat * Math.PI) / 180)
  const coordinates = Array.from({ length: steps + 1 }, (_, i) => {
    const a = (2 * Math.PI * (i % steps)) / steps
    return [centre.lon + dLon * Math.sin(a), centre.lat + dLat * Math.cos(a)]
  })
  return { type: 'Feature', properties: {}, geometry: { type: 'Polygon', coordinates: [coordinates] } }
}

/** One ring per buoy: the area a boat must pass through to round it. */
export function buoyRings(marks: Point[], radiusNm: number): FeatureCollection<Polygon> {
  return { type: 'FeatureCollection', features: marks.map((m) => ring(m, radiusNm)) }
}
