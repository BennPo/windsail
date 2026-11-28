import type { FeatureCollection } from 'geojson'

export type Coord = [number, number]

/** The outline of every polygon as lines, leaving out segments that `isBorder` says are only a clip edge. */
export function coastLines(land: FeatureCollection, isBorder: (a: Coord, b: Coord) => boolean): FeatureCollection {
  const lines: Coord[][] = []
  const trace = (ring: Coord[]) => {
    let run: Coord[] = []
    for (let i = 0; i + 1 < ring.length; i++) {
      if (isBorder(ring[i], ring[i + 1])) {
        if (run.length > 1) lines.push(run)
        run = []
      } else {
        if (run.length === 0) run.push(ring[i])
        run.push(ring[i + 1])
      }
    }
    if (run.length > 1) lines.push(run)
  }
  for (const feature of land.features) {
    const g = feature.geometry
    if (g.type === 'Polygon') g.coordinates.forEach((r) => trace(r as Coord[]))
    else if (g.type === 'MultiPolygon') g.coordinates.forEach((poly) => poly.forEach((r) => trace(r as Coord[])))
  }
  return { type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry: { type: 'MultiLineString', coordinates: lines } }] }
}

/** A segment lying exactly on a whole-degree meridian or parallel: the clip edge between two 1 degree tiles. */
export const onTileEdge = (a: Coord, b: Coord) =>
  (a[0] === b[0] && Number.isInteger(a[0])) || (a[1] === b[1] && Number.isInteger(a[1]))
