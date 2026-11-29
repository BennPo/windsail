import * as maplibregl from 'maplibre-gl'
import type { FeatureCollection, GeoJSON } from 'geojson'
import { coastLines, type Coord } from './coast'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'

// Under Vite the library cannot find its own worker file, so point it there explicitly (works in dev and in a build).
maplibregl.setWorkerUrl(workerUrl)

export const SEA = '#bfe6f7'
export const LAND = '#e9dfb4'
export const LAND_EDGE = '#b8a768'

/** A map with no tiles, no fonts and no network: sea as the background, our own GeoJSON on top. */
export function createMap(container: HTMLElement, center: [number, number], zoom: number,
  limits: { maxBounds?: maplibregl.LngLatBoundsLike; minZoom?: number } = {}): maplibregl.Map {
  const map = new maplibregl.Map({
    container,
    style: { version: 8, sources: {}, layers: [{ id: 'sea', type: 'background', paint: { 'background-color': SEA } }] },
    center,
    zoom,
    minZoom: limits.minZoom ?? 1,
    maxBounds: limits.maxBounds,
    maxZoom: 17,
    dragRotate: false,
    pitchWithRotate: false,
    maxPitch: 0,
    attributionControl: false,
  })
  map.touchZoomRotate.disableRotation()
  map.addControl(new maplibregl.ScaleControl({ maxWidth: 140, unit: 'nautical' }), 'bottom-left')
  map.addControl(
    new maplibregl.AttributionControl({
      compact: true,
      customAttribution: '© OpenStreetMap contributors · Open-Meteo.com (CC BY 4.0) · MapLibre',
    }),
    'bottom-right',
  )
  return map
}

const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

/** Land as a fill (source `id`) and a coast outline (source `id-coast`). `minzoom` / `maxzoom` let layers hand over. */
export function addLandLayers(map: maplibregl.Map, id: string, opts: { minzoom?: number; maxzoom?: number } = {}) {
  map.addSource(id, { type: 'geojson', data: EMPTY })
  map.addSource(`${id}-coast`, { type: 'geojson', data: EMPTY })
  map.addLayer({ id: `${id}-fill`, type: 'fill', source: id, ...opts, paint: { 'fill-color': LAND } })
  map.addLayer({
    id: `${id}-edge`, type: 'line', source: `${id}-coast`, ...opts,
    paint: { 'line-color': LAND_EDGE, 'line-width': 1 },
  })
}

/** Set a land layer's data: the fill from `land`, the coast outline without the clip edges. */
export function setLand(map: maplibregl.Map, id: string, land: FeatureCollection, isBorder?: (a: Coord, b: Coord) => boolean) {
  setGeoJSON(map, id, land)
  setGeoJSON(map, `${id}-coast`, isBorder ? coastLines(land, isBorder) : land)
}

export function setGeoJSON(map: maplibregl.Map, sourceId: string, data: GeoJSON) {
  const source = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined
  source?.setData(data)
}

export { EMPTY }
export { onTileEdge } from './coast'
