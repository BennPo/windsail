import type * as maplibregl from 'maplibre-gl'
import type { WindGrid } from '../api/types'
import { EDGE_BAND, edgeAlpha } from './windShading'

const COUNT = 1400          // particles
const STREAK_ALPHA = 0.6    // a streak's opacity well inside the area
const FADE_STEPS = 6        // steps of opacity a streak passes through as it nears the edge
const TRAIL = 7             // positions kept for each streak
const PX_PER_KN_S = 5       // how fast a streak crawls across the screen for each knot of wind
const MIN_LIFE = 50, MAX_LIFE = 120   // frames

interface Particle { trail: [number, number][]; life: number }

/** Thin streaks that drift with the wind, drawn on a canvas laid over the map. The trails stay on the sea when the map moves. */
export class WindStreaks {
  private canvas = document.createElement('canvas')
  private context = this.canvas.getContext('2d')!
  private particles: Particle[] = []
  private grid: WindGrid | null = null
  private raf = 0
  private last = 0
  private map: maplibregl.Map

  constructor(map: maplibregl.Map, container: HTMLElement) {
    this.map = map
    this.canvas.className = 'streaks'
    this.canvas.setAttribute('aria-hidden', 'true')
    container.appendChild(this.canvas)
  }

  setGrid(grid: WindGrid) { this.grid = grid }

  start() {
    if (this.raf) return
    this.last = performance.now()
    const frame = (now: number) => {
      this.raf = requestAnimationFrame(frame)
      if (now - this.last < 30) return          // about 30 frames a second is plenty for streaks
      const dt = Math.min((now - this.last) / 1000, 0.1)
      this.last = now
      this.step(dt)
    }
    this.raf = requestAnimationFrame(frame)
  }

  stop() {
    cancelAnimationFrame(this.raf)
    this.raf = 0
    this.context.clearRect(0, 0, this.canvas.width, this.canvas.height)
  }

  destroy() { this.stop(); this.canvas.remove() }

  /**
   * Wind at a point (knots east and north), interpolated between the grid's cells, and how opaque to draw a streak
   * there (fading out towards the edge, as the shading does); null outside the area.
   */
  private wind(lon: number, lat: number): [number, number, number] | null {
    const g = this.grid
    if (!g) return null
    const [south, west, north, east] = g.bbox
    const fx = ((lon - west) / (east - west)) * (g.nx - 1), fy = ((north - lat) / (north - south)) * (g.ny - 1)
    if (fx < 0 || fy < 0 || fx > g.nx - 1 || fy > g.ny - 1) return null
    const x0 = Math.min(Math.floor(fx), g.nx - 2), y0 = Math.min(Math.floor(fy), g.ny - 2)
    const tx = fx - x0, ty = fy - y0
    const at = (a: number[], x: number, y: number) => a[y * g.nx + x]
    const mix = (a: number[]) =>
      (at(a, x0, y0) * (1 - tx) + at(a, x0 + 1, y0) * tx) * (1 - ty) + (at(a, x0, y0 + 1) * (1 - tx) + at(a, x0 + 1, y0 + 1) * tx) * ty
    return [mix(g.u), mix(g.v), edgeAlpha(fx, fy, g.nx, g.ny, EDGE_BAND)]
  }

  private spawn(): Particle {
    const g = this.grid!
    const view = this.map.getBounds()
    const [south, west, north, east] = g.bbox
    const lon = Math.max(west, view.getWest()) + Math.random() * (Math.min(east, view.getEast()) - Math.max(west, view.getWest()))
    const lat = Math.max(south, view.getSouth()) + Math.random() * (Math.min(north, view.getNorth()) - Math.max(south, view.getSouth()))
    return { trail: [[lon, lat]], life: MIN_LIFE + Math.random() * (MAX_LIFE - MIN_LIFE) }
  }

  private step(dt: number) {
    if (!this.grid) return
    const { map, canvas, context } = this
    const box = map.getContainer()
    if (canvas.width !== box.clientWidth || canvas.height !== box.clientHeight) { canvas.width = box.clientWidth; canvas.height = box.clientHeight }
    context.clearRect(0, 0, canvas.width, canvas.height)
    context.lineWidth = 1.4
    context.lineCap = 'round'
    while (this.particles.length < COUNT) { const p = this.spawn(); p.life *= Math.random(); this.particles.push(p) }   // stagger the first lifetimes

    // Streaks are grouped into a few steps of opacity, so a handful of strokes draw them all.
    const paths = Array.from({ length: FADE_STEPS }, () => new Path2D())
    this.particles.forEach((p, i) => {
      const [lon, lat] = p.trail[p.trail.length - 1]
      const w = this.wind(lon, lat)
      p.life -= 1
      if (!w || p.life <= 0) { this.particles[i] = this.spawn(); return }
      const here = map.project([lon, lat])
      const next = map.unproject([here.x + w[0] * PX_PER_KN_S * dt, here.y - w[1] * PX_PER_KN_S * dt])
      p.trail.push([next.lng, next.lat])
      if (p.trail.length > TRAIL) p.trail.shift()
      const step = Math.round(w[2] * FADE_STEPS)
      if (step === 0) return                       // too close to the edge to see
      const path = paths[step - 1]
      const start = map.project(p.trail[0])
      path.moveTo(start.x, start.y)
      for (let k = 1; k < p.trail.length; k++) { const q = map.project(p.trail[k]); path.lineTo(q.x, q.y) }
    })
    paths.forEach((path, k) => {
      context.strokeStyle = `rgba(255,255,255,${(STREAK_ALPHA * (k + 1)) / FADE_STEPS})`
      context.stroke(path)
    })
  }
}
