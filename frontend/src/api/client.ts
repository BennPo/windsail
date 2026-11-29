import type { Geometry } from 'geojson'
import type {
  BoatInfo, CourseRequest, FeatureCollection, Point, RaceInfo, Results, WindGrid,
} from './types'

export class ApiError extends Error {
  readonly status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/** The API's `detail` is a string, or a list of validation problems; turn either into one readable sentence. */
function messageFrom(detail: unknown, status: number): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((d) => (typeof d?.msg === 'string' ? d.msg : 'Invalid value')).join('; ')
  }
  return `The server answered ${status}`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new ApiError('Cannot reach the WindSail server. Is the backend running?', 0)
  }
  if (!response.ok) {
    let detail: unknown
    try { detail = (await response.json()).detail } catch { /* not JSON */ }
    throw new ApiError(messageFrom(detail, response.status), response.status)
  }
  return response.json() as Promise<T>
}

const post = (body: unknown): RequestInit => ({
  method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body),
})

export const api = {
  boats: () => request<BoatInfo[]>('/api/boats'),
  overviewLand: () => request<Geometry>('/api/overview-land'),
  tile: (lat: number, lon: number) => request<FeatureCollection>(`/api/coastline/tile/${lat}/${lon}`),
  checkPoints: (points: Point[]) =>
    request<{ points: { on_land: boolean }[] }>('/api/check-points', post({ points })),
  createRace: (course: CourseRequest) => request<RaceInfo>('/api/races', post(course)),
  restart: (id: string) => request<RaceInfo>(`/api/races/${id}/restart`, post({})),
  coastline: (id: string) => request<FeatureCollection>(`/api/races/${id}/coastline`),
  wind: (id: string, epoch?: number) =>
    request<WindGrid>(`/api/races/${id}/wind${epoch === undefined ? '' : `?epoch=${epoch}`}`),
  results: (id: string) => request<Results>(`/api/races/${id}/results`),
}
