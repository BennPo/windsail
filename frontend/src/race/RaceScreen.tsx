import type { Feature } from 'geojson'
import * as maplibregl from 'maplibre-gl'
import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import type { Speed } from '../api/live'
import type { BoatInfo, RaceInfo } from '../api/types'
import { createMap, EMPTY, setGeoJSON } from '../map/createMap'
import { gustFeatures } from '../map/gusts'
import { addBoatIcons } from '../map/icons'
import { attachLand } from '../map/landTiles'
import { makeMarker, pinElement, updatePin } from '../map/markers'
import { buoyRings } from '../map/rings'
import { WIND_MAX, WindShading } from '../map/windShading'
import { WindStreaks } from '../map/windStreaks'
import { Helm } from './Helm'
import { ControlsPanel } from './ControlsPanel'
import { turn } from './format'
import { ResultsCard } from './ResultsCard'
import { WindLegend } from './WindLegend'
import { keySteerStep } from './steer'
import { useRace } from './useRace'

interface Props { race: RaceInfo; boat: BoatInfo; onNewCourse: () => void }

const TRACK_COLOURS: Record<string, string> = { player: '#ff7a1a', computer: '#ffffff' }
const SMOOTHING_S = 0.25       // the drawn boat glides to the latest position over about this long
const HEADING_SEND_MS = 50     // at most 20 heading messages a second
const FIRST_LAND_LAYER = 'overview-fill'   // attachLand's lowest layer: the gusts go just under it

interface Drawn { lat: number; lon: number; heading: number }

const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** The map's padding that keeps the boat in the part of the screen the controls do not cover. */
function freeArea(): maplibregl.PaddingOptions {
  return window.innerWidth <= 820
    ? { top: 0, right: 0, left: 0, bottom: Math.round(window.innerHeight * 0.46) }
    : { top: 0, right: 0, bottom: 0, left: 380 }
}

const isTyping = (target: EventTarget | null) =>
  target instanceof HTMLElement && ['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName)

export function RaceScreen({ race, onNewCourse }: Props) {
  const { state, results, error, live, latest, tracks, reconnect, clearError } = useRace(race.race_id)
  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const pins = useRef<maplibregl.Marker[]>([])
  const [mapReady, setMapReady] = useState(false)
  const [follow, setFollow] = useState(true)
  const followRef = useRef(true)
  const [target, setTargetState] = useState(0)
  const targetRef = useRef<number | null>(null)
  const lastSent = useRef(0)
  const keys = useRef(new Set<string>())
  const shading = useRef<WindShading | null>(null)
  const streaks = useRef<WindStreaks | null>(null)
  const [windRange, setWindRange] = useState<{ lo: number; hi: number } | null>(null)
  const [streaksOn, setStreaksOn] = useState(() => !reducedMotion())

  useEffect(() => { followRef.current = follow }, [follow])    // the frame loop reads it without re-rendering
  const { course } = race
  const [south, west, north, east] = race.bbox

  /** Set the heading to steer: remember it, show it, and tell the server (not more than 20 times a second). */
  const steerTo = useCallback((degrees: number, force = false) => {
    const deg = ((degrees % 360) + 360) % 360
    targetRef.current = deg
    setTargetState((old) => (Math.round(old) === Math.round(deg) ? old : deg))
    const now = performance.now()
    if (force || now - lastSent.current >= HEADING_SEND_MS) {
      lastSent.current = now
      live.current?.heading(deg)
    }
  }, [live])

  // --- the map: created once -------------------------------------------------------------
  useEffect(() => {
    if (!container.current) return
    const points = [course.start, ...course.marks]
    const map = createMap(container.current, [(west + east) / 2, (south + north) / 2], 10)
    mapRef.current = map
    if (import.meta.env.DEV) Object.assign(window, { __map: map })   // for the browser test harness
    const markers = pins.current

    let detachLand = () => {}
    map.on('load', async () => {
      shading.current = new WindShading(map, race.bbox)       // under the land, so it is added first
      detachLand = attachLand(map)                            // land everywhere, also past the race area
      map.addSource('gusts', { type: 'geojson', data: EMPTY })  // above the wind shading, below the land
      map.addLayer({ id: 'gusts', type: 'fill', source: 'gusts', paint: { 'fill-color': ['get', 'colour'], 'fill-opacity': ['get', 'opacity'] } }, FIRST_LAND_LAYER)
      map.addSource('course', { type: 'geojson', data: { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: points.map((p) => [p.lon, p.lat]) } } })
      map.addLayer({ id: 'course-line', type: 'line', source: 'course', paint: { 'line-color': '#1b2430', 'line-width': 2, 'line-opacity': 0.7, 'line-dasharray': [2, 2] } })
      map.addSource('rings', { type: 'geojson', data: buoyRings(course.marks, race.round_radius_nm) })
      map.addLayer({ id: 'rings-fill', type: 'fill', source: 'rings', paint: { 'fill-color': '#e8590c', 'fill-opacity': 0.18 } })
      map.addLayer({ id: 'rings-line', type: 'line', source: 'rings', paint: { 'line-color': '#e8590c', 'line-width': 1.5, 'line-opacity': 0.9 } })
      for (const name of Object.keys(TRACK_COLOURS)) {
        map.addSource(`track-${name}`, { type: 'geojson', data: EMPTY })
        map.addLayer({ id: `track-${name}-casing`, type: 'line', source: `track-${name}`, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': '#0a2f5f', 'line-width': 5, 'line-opacity': 0.5 } })
        map.addLayer({ id: `track-${name}`, type: 'line', source: `track-${name}`, layout: { 'line-cap': 'round', 'line-join': 'round' }, paint: { 'line-color': TRACK_COLOURS[name], 'line-width': 2.5 } })
      }
      await addBoatIcons(map)
      map.addSource('boats', { type: 'geojson', data: EMPTY })
      map.addLayer({
        id: 'boats', type: 'symbol', source: 'boats',
        layout: { 'icon-image': ['get', 'icon'], 'icon-rotate': ['get', 'heading'], 'icon-rotation-alignment': 'map', 'icon-allow-overlap': true, 'icon-ignore-placement': true },
      })
      course.marks.forEach((m, i) => {
        const el = pinElement(String(i + 1), i === course.marks.length - 1 ? 'finish' : 'mark')
        markers.push(makeMarker(el, [m.lon, m.lat]).addTo(map))
      })
      markers.push(makeMarker(pinElement('S', 'start'), [course.start.lon, course.start.lat]).addTo(map))
      const bounds = new maplibregl.LngLatBounds()
      points.forEach((p) => bounds.extend([p.lon, p.lat]))
      map.fitBounds(bounds, { padding: { top: 90, bottom: 90, left: window.innerWidth <= 820 ? 40 : 400, right: 90 }, duration: 0, maxZoom: 14 })
      streaks.current = new WindStreaks(map, container.current!)
      setMapReady(true)
    })
    map.on('dragstart', () => setFollow(false))   // the player took the camera
    return () => {
      detachLand()
      markers.forEach((m) => m.remove()); markers.length = 0
      streaks.current?.destroy(); streaks.current = null; shading.current = null
      map.remove(); mapRef.current = null; setMapReady(false)
    }
  }, [race.race_id, race.round_radius_nm, course, west, south, east, north, race.bbox])

  // --- the wind: shade the sea and steer the streaks, refreshed every 10 minutes of race time ----
  const windBucket = Math.floor((state?.epoch ?? race.start_epoch) / 600)
  useEffect(() => {
    if (!mapReady) return
    let cancelled = false
    api.wind(race.race_id, windBucket * 600).then((grid) => {
      if (cancelled) return
      const range = shading.current?.update(grid)
      if (range) setWindRange(range)
      streaks.current?.setGrid(grid)
    }).catch(() => {})
    return () => { cancelled = true }
  }, [mapReady, windBucket, race.race_id])

  useEffect(() => {
    if (!mapReady) return
    if (streaksOn) streaks.current?.start(); else streaks.current?.stop()
  }, [mapReady, streaksOn])

  // --- the gusts: redrawn with every state, in the colours the legend shows (still drawn under reduced motion) ----
  const gusts = state?.gusts
  useEffect(() => {
    if (!mapReady || !gusts || !mapRef.current) return
    setGeoJSON(mapRef.current, 'gusts', gustFeatures(gusts, windRange ?? { lo: 0, hi: WIND_MAX }, race.bbox))
  }, [mapReady, gusts, windRange, race.bbox])

  // --- keyboard --------------------------------------------------------------------------
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (isTyping(e.target) || e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key.toLowerCase()
      if (['arrowleft', 'arrowright', 'a', 'd'].includes(k)) { keys.current.add(k); e.preventDefault() }
      else if (k === ' ' && !(e.target instanceof HTMLButtonElement)) {
        e.preventDefault()
        if (latest.current?.paused) live.current?.resume(); else live.current?.pause()
      }
    }
    const up = (e: KeyboardEvent) => { keys.current.delete(e.key.toLowerCase()) }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    return () => { window.removeEventListener('keydown', down); window.removeEventListener('keyup', up) }
  }, [latest, live])

  // --- the frame loop: steering, smooth boats, tracks, camera -----------------------------
  useEffect(() => {
    if (!mapReady) return
    const map = mapRef.current!
    const drawn: Record<string, Drawn> = {}
    const trackCounts: Record<string, number> = {}
    let lastTime = performance.now(), lastT = -1, frame = 0

    const loop = (now: number) => {
      const dt = Math.min((now - lastTime) / 1000, 0.25)
      lastTime = now
      const s = latest.current

      if (s) {
        if (s.t < lastT) { for (const k of Object.keys(drawn)) delete drawn[k]; for (const k of Object.keys(trackCounts)) trackCounts[k] = 0 }   // restarted
        lastT = s.t
        if (targetRef.current === null) steerTo(s.boats.player?.heading ?? 0, true)

        const left = keys.current.has('arrowleft') || keys.current.has('a'), right = keys.current.has('arrowright') || keys.current.has('d')
        if ((left !== right) && !s.done && !s.paused) {
          steerTo((targetRef.current ?? 0) + (right ? 1 : -1) * keySteerStep(keys.current.has('shift'), dt))
        }

        const k = 1 - Math.exp(-dt / SMOOTHING_S)
        const features: Feature[] = []
        for (const [name, b] of Object.entries(s.boats)) {
          const d = (drawn[name] ??= { lat: b.lat, lon: b.lon, heading: b.heading })
          d.lat += (b.lat - d.lat) * k
          d.lon += (b.lon - d.lon) * k
          d.heading = (d.heading + turn(d.heading, b.heading) * k + 360) % 360
          features.push({ type: 'Feature', properties: { icon: name, heading: d.heading }, geometry: { type: 'Point', coordinates: [d.lon, d.lat] } })
        }
        setGeoJSON(map, 'boats', { type: 'FeatureCollection', features })

        for (const [name, points] of Object.entries(tracks.current)) {
          if (points.length !== trackCounts[name]) {
            trackCounts[name] = points.length
            setGeoJSON(map, `track-${name}`, { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: points.map(([lat, lon]) => [lon, lat]) } })
          }
        }
        if (followRef.current && drawn.player) map.jumpTo({ center: [drawn.player.lon, drawn.player.lat], padding: freeArea() })

        // buoy pins: the next one for the player is orange, rounded ones fade
        if (frame % 10 === 0) {
          const next = s.boats.player?.next_mark ?? 0
          pins.current.forEach((marker, i) => {
            if (i >= course.marks.length) return
            const last = i === course.marks.length - 1
            updatePin(marker.getElement(), String(i + 1), last ? 'finish' : 'mark', { next: i === next, done: i < next })
          })
        }
      }
      frame++
      raf = requestAnimationFrame(loop)
    }
    let raf = requestAnimationFrame(loop)
    const shift = (e: KeyboardEvent) => { if (e.key === 'Shift') { if (e.type === 'keydown') keys.current.add('shift'); else keys.current.delete('shift') } }
    window.addEventListener('keydown', shift)
    window.addEventListener('keyup', shift)
    return () => { cancelAnimationFrame(raf); window.removeEventListener('keydown', shift); window.removeEventListener('keyup', shift) }
  }, [mapReady, latest, tracks, steerTo, course.marks.length])

  // --- controls --------------------------------------------------------------------------
  const wholeCourse = () => {
    const map = mapRef.current
    if (!map) return
    const bounds = new maplibregl.LngLatBounds()
    ;[course.start, ...course.marks].forEach((p) => bounds.extend([p.lon, p.lat]))
    setFollow(false)
    map.fitBounds(bounds, { padding: { top: 90, bottom: 90, left: 400, right: 90 }, duration: 500, maxZoom: 14 })
  }

  const again = async () => {
    try {
      await api.restart(race.race_id)
      targetRef.current = null
      setFollow(true)
      reconnect()
    } catch { /* the banner below reports a lost connection */ }
  }

  const me = state?.boats.player
  return (
    <div className="race">
      <div ref={container} className="map" aria-label="Race map" />
      <ControlsPanel
        state={state} follow={follow}
        onSpeed={(s: Speed) => live.current?.speed(s)}
        onPause={() => live.current?.pause()} onResume={() => live.current?.resume()}
        onFollow={() => setFollow((f) => !f)} onWholeCourse={wholeCourse}
        onReset={again} onEnd={() => live.current?.end()}
      />
      <Helm heading={me?.heading ?? 0} target={target} windFrom={me?.twd ?? null} windKn={me?.tws ?? null}
        beatAngle={me?.beat_angle ?? null} disabled={!state || state.done} onTarget={(d) => steerTo(d, true)} />
      <WindLegend range={windRange} streaks={streaksOn} onStreaks={setStreaksOn} reducedMotion={reducedMotion()} />
      {error && !results && (
        <div className="banner panel" role="alert">
          <p className="error">{error}</p>
          <button className="btn btn--secondary" onClick={() => { clearError(); reconnect() }}>Reconnect</button>
        </div>
      )}
      {results && <ResultsCard results={results} opponent={race.opponent} onAgain={again} onNewCourse={onNewCourse} />}
    </div>
  )
}
