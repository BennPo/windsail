/** h:mm:ss for a number of seconds. */
export function clock(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60
  return `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

const POINTS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW']

/** The compass point of a bearing in degrees, e.g. 225 is "SW". */
export function compassPoint(deg: number): string {
  return POINTS[Math.round((((deg % 360) + 360) % 360) / 22.5) % 16]
}

export const degrees3 = (deg: number) => String(Math.round(((deg % 360) + 360) % 360) % 360).padStart(3, '0') + '°'

/** The signed shortest turn from `from` to `to`, in -180..180. */
export function turn(from: number, to: number): number {
  return ((((to - from) % 360) + 540) % 360) - 180
}

/** The forecast time a race epoch stands for, in the viewer's own time zone. */
export function forecastTime(epoch: number): string {
  return new Date(epoch * 1000).toLocaleString(undefined, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}
