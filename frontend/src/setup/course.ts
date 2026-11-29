import type { Point } from '../api/types'

/** A coordinate pair as typed: strings, so a half-typed "50." is not thrown away. */
export interface Draft { lat: string; lon: string }

export const blank = (): Draft => ({ lat: '', lon: '' })

export function toDraft(p: Point): Draft {
  return { lat: p.lat.toFixed(5), lon: p.lon.toFixed(5) }
}

/** The point a draft stands for, or null while it is empty, half-typed or out of range. */
export function toPoint(d: Draft): Point | null {
  if (d.lat.trim() === '' || d.lon.trim() === '') return null
  const lat = Number(d.lat), lon = Number(d.lon)
  if (!Number.isFinite(lat) || !Number.isFinite(lon) || Math.abs(lat) > 90 || Math.abs(lon) > 180) return null
  return { lat, lon }
}

/** The only area WindSail covers (the UK, Ireland, the Channel). Keep in step with UK_BBOX in backend/simulation/coastline.py. */
export const UK_BOUNDS = { south: 49, west: -11, north: 61, east: 2.5 }

export function inUk(p: Point): boolean {
  return p.lat >= UK_BOUNDS.south && p.lat <= UK_BOUNDS.north && p.lon >= UK_BOUNDS.west && p.lon <= UK_BOUNDS.east
}

export const MAX_COURSE_DEG = 1.5   // keep in step with the API (backend/main.py)

/** A buoy is rounded within ROUND_RADIUS_NM; legs must be at least 4 radii long. Keep in step with backend/simulation/race.py. */
export const MIN_LEG_NM = 0.06

/** Straight-line distance in nautical miles, good enough for the short legs this is used on. */
export function legNm(a: Point, b: Point): number {
  const dLat = (b.lat - a.lat) * 60
  const dLon = (b.lon - a.lon) * 60 * Math.cos((((a.lat + b.lat) / 2) * Math.PI) / 180)
  return Math.hypot(dLat, dLon)
}

export function spread(points: Point[]): number {
  if (points.length < 2) return 0
  const lats = points.map((p) => p.lat), lons = points.map((p) => p.lon)
  return Math.max(Math.max(...lats) - Math.min(...lats), Math.max(...lons) - Math.min(...lons))
}

export interface Course { start: Draft; marks: Draft[] }

/** The next click goes to the start, then to the first empty buoy row, then to a new buoy. */
export function place(course: Course, p: Point): Course {
  if (!inUk(p)) return course
  const draft = toDraft(p)
  if (!toPoint(course.start)) return { ...course, start: draft }
  const empty = course.marks.findIndex((m) => !toPoint(m))
  if (empty >= 0) return { ...course, marks: course.marks.map((m, i) => (i === empty ? draft : m)) }
  return { ...course, marks: [...course.marks, draft] }
}

/** Why the course cannot be started yet, or null when it can. */
export function problem(course: Course, onLand: Record<string, boolean>): string | null {
  const start = toPoint(course.start)
  if (!start) return 'Click the map to place the start.'
  if (course.marks.length === 0) return 'Add at least one buoy. The last buoy is the finish.'
  const marks = course.marks.map(toPoint)
  if (marks.some((m) => !m)) return 'Place every buoy, or remove the empty ones.'
  if (![start, ...(marks as Point[])].every(inUk)) return 'A point is outside the UK area. Move it inside the map limits (latitude 49 to 61, longitude -11 to 2.5).'
  if (Object.values(onLand).some(Boolean)) return 'A point is on land. Move it into the water.'
  if (spread([start, ...(marks as Point[])]) > MAX_COURSE_DEG) {
    return `The course is too large. Keep every point within ${MAX_COURSE_DEG}° of the others (about 90 nautical miles).`
  }
  const points = [start, ...(marks as Point[])]
  for (let i = 1; i < points.length; i++) {
    if (legNm(points[i - 1], points[i]) < MIN_LEG_NM) {
      const name = i === points.length - 1 ? 'The finish' : `Buoy ${i}`
      return `${name} is too close to the point before it. Keep buoys at least ${MIN_LEG_NM} nautical miles apart.`
    }
  }
  return null
}
