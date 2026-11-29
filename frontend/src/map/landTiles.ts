import type * as maplibregl from 'maplibre-gl'
import { api } from '../api/client'
import type { FeatureCollection } from '../api/types'
import { addLandLayers, onTileEdge, setLand } from './createMap'

export interface View { south: number; west: number; north: number; east: number }

/** The 1 degree tiles ([lat, lon] of their south-west corners) that cover a view, or null when there are more than maxTiles. */
export function tilesForView(view: View, maxTiles: number): [number, number][] | null {
  const keys: [number, number][] = []
  for (let lat = Math.floor(view.south); lat <= Math.floor(view.north); lat++) {
    for (let lon = Math.floor(view.west); lon <= Math.floor(view.east); lon++) {
      keys.push([lat, lon])
      if (keys.length > maxTiles) return null
    }
  }
  return keys
}

/**
 * Land on a map: the simplified overview below detailMinZoom, the full-resolution 1 degree tiles from there,
 * loaded once each as the view moves. Call after the map's `load`. Returns a function that stops loading.
 */
export function attachLand(map: maplibregl.Map, { detailMinZoom = 7, maxTiles = 16 } = {}): () => void {
  const tiles = new Map<string, FeatureCollection>()
  const loading = new Set<string>()
  let stopped = false

  addLandLayers(map, 'overview', { maxzoom: detailMinZoom })
  addLandLayers(map, 'detail', { minzoom: detailMinZoom })
  api.overviewLand()
    .then((geometry) => {
      if (!stopped) setLand(map, 'overview', { type: 'FeatureCollection', features: [{ type: 'Feature', properties: {}, geometry }] })
    })
    .catch(() => {})

  const loadDetail = () => {
    if (stopped || map.getZoom() < detailMinZoom) return
    const b = map.getBounds()
    const keys = tilesForView({ south: b.getSouth(), west: b.getWest(), north: b.getNorth(), east: b.getEast() }, maxTiles)
    for (const [lat, lon] of keys ?? []) {
      const key = `${lat}/${lon}`
      if (tiles.has(key) || loading.has(key)) continue
      loading.add(key)
      api.tile(lat, lon)
        .then((tile) => {
          if (stopped) return
          tiles.set(key, tile)
          const features = [...tiles.values()].flatMap((t) => t.features)
          setLand(map, 'detail', { type: 'FeatureCollection', features }, onTileEdge)
        })
        .catch(() => {})
        .finally(() => loading.delete(key))
    }
  }

  loadDetail()
  map.on('moveend', loadDetail)
  return () => { stopped = true; map.off('moveend', loadDetail) }
}
