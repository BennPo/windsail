// Shapes of the WindSail API (backend/main.py, backend/sessions.py, backend/simulation/race.py).

export interface Point { lat: number; lon: number }

export interface BoatInfo { id: string; name: string; image: string }

export interface CourseRequest {
  boat_id: string
  start: Point
  marks: Point[]
  opponent: boolean
}

/** south, west, north, east */
export type BBox = [number, number, number, number]

export interface RaceInfo {
  race_id: string
  boat_id: string
  opponent: boolean
  /** A buoy counts as rounded when a boat passes within this many nautical miles. */
  round_radius_nm: number
  start_epoch: number
  bbox: BBox
  course: { start: Point; marks: Point[] }
}

export type BoatStatus = 'sailing' | 'finished' | 'out_of_area' | 'ended'

export interface BoatState {
  lat: number
  lon: number
  heading: number
  speed: number
  status: BoatStatus
  reason: string | null
  next_mark: number
  blocked: boolean
  groundings: number
  tacks: number
  /** true wind direction (where it comes from), speed in knots, true wind angle, the boat's no-sail half-angle */
  twd: number | null
  tws: number | null
  twa: number | null
  beat_angle: number | null
  dist_to_mark_nm: number | null
  bearing_to_mark: number | null
}

export type LatLon = [number, number]

export interface RaceState {
  type: 'state'
  t: number
  epoch: number
  done: boolean
  marks_total: number
  boats: Record<string, BoatState>
  /** new track points since the previous message */
  tracks: Record<string, LatLon[]>
  scale: number
  paused: boolean
  /** the live gust patches, drifting with the wind */
  gusts: Gust[]
}

/** A gust patch: its centre, its radius in nautical miles and the wind speed at its centre right now (knots). */
export interface Gust { lat: number; lon: number; radius_nm: number; kn: number }

export interface BoatResult {
  status: BoatStatus
  reason: string | null
  elapsed_s: number
  distance_nm: number
  tacks: number
  groundings: number
  marks_rounded: number
  mark_times: number[]
  stuck_s: number
}

export interface Results {
  boats: Record<string, BoatResult>
  winner: string | null
  t: number
  done: boolean
}

export interface WindGrid {
  bbox: BBox
  nx: number
  ny: number
  epoch: number
  /** row-major, northern row first; knots toward east / north, and speed */
  u: number[]
  v: number[]
  speed: number[]
  max_speed: number
}

export type { Feature, FeatureCollection, Geometry, GeoJSON } from 'geojson'
