import type { Feature } from 'geojson'
import * as maplibregl from 'maplibre-gl'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api/client'
import type { BoatInfo, Point, RaceInfo } from '../api/types'
import { createMap, EMPTY, setGeoJSON } from '../map/createMap'
import { attachLand } from '../map/landTiles'
import { makeMarker, pinElement, type MarkerKind, updatePin } from '../map/markers'
import { blank, type Course, type Draft, place, problem, toDraft, toPoint, UK_BOUNDS } from './course'
import { CoursePanel } from './CoursePanel'

const FALMOUTH_DEMO: Course = {     // a basic course off Falmouth; run scripts/prewarm_demo.py to cache its data for offline use
  start: toDraft({ lat: 50.15659, lon: -5.05092 }),
  marks: [
    toDraft({ lat: 50.15753, lon: -5.05015 }), toDraft({ lat: 50.15705, lon: -5.04853 }), toDraft({ lat: 50.15783, lon: -5.04121 }),
    toDraft({ lat: 50.15341, lon: -5.03607 }), toDraft({ lat: 50.14765, lon: -5.03483 }), toDraft({ lat: 50.13778, lon: -5.03206 }),
  ],
}

interface Props { boats: BoatInfo[]; onStart: (race: RaceInfo, boat: BoatInfo) => void }

interface Pin { key: string; label: string; kind: MarkerKind; point: Point; set: (d: Draft) => void }

export function SetupScreen({ boats, onStart }: Props) {
  const [course, setCourse] = useState<Course>({ start: blank(), marks: [] })
  const [boatId, setBoatId] = useState(boats[0]?.id ?? '')
  const [opponent, setOpponent] = useState(true)
  const [onLand, setOnLand] = useState<Record<string, boolean>>({})
  const [starting, setStarting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const container = useRef<HTMLDivElement>(null)
  const mapRef = useRef<maplibregl.Map | null>(null)
  const markers = useRef(new Map<string, maplibregl.Marker>())

  // The pins as the map shows them: only points that are valid numbers.
  const pins = useMemo<Pin[]>(() => {
    const list: Pin[] = []
    const start = toPoint(course.start)
    if (start) list.push({ key: 'start', label: 'S', kind: 'start', point: start, set: (d) => setCourse((c) => ({ ...c, start: d })) })
    course.marks.forEach((m, i) => {
      const point = toPoint(m)
      const last = i === course.marks.length - 1
      if (point) {
        list.push({
          key: `m${i}`, label: String(i + 1), kind: last ? 'finish' : 'mark', point,
          set: (d) => setCourse((c) => ({ ...c, marks: c.marks.map((x, j) => (j === i ? d : x)) })),
        })
      }
    })
    return list
  }, [course])
  const landNow = useMemo(() => (pins.length === 0 ? {} : onLand), [pins, onLand])    // nothing placed, nothing on land
  const pinsRef = useRef(pins)
  useEffect(() => { pinsRef.current = pins }, [pins])      // the drag handler reads the latest pins

  // --- the map: created once --------------------------------------------------------------
  useEffect(() => {
    if (!container.current) return
    const map = createMap(container.current, [-4.25, 55], 5,
      { minZoom: 4, maxBounds: [[UK_BOUNDS.west - 1, UK_BOUNDS.south - 0.5], [UK_BOUNDS.east + 1, UK_BOUNDS.north + 0.5]] })
    mapRef.current = map
    if (import.meta.env.DEV) Object.assign(window, { __map: map })   // for the browser test harness
    let detachLand = () => {}
    map.on('load', () => {
      detachLand = attachLand(map)
      map.addSource('course', { type: 'geojson', data: EMPTY })
      map.addLayer({
        id: 'course-line', type: 'line', source: 'course',
        paint: { 'line-color': '#1b2430', 'line-width': 2, 'line-dasharray': [2, 2] },
      })
    })
    map.on('click', (event) => setCourse((c) => place(c, { lat: event.lngLat.lat, lon: event.lngLat.lng })))
    const markerMap = markers.current
    return () => { detachLand(); markerMap.forEach((m) => m.remove()); markerMap.clear(); map.remove(); mapRef.current = null }
  }, [])

  // --- pins and the course line follow the course -----------------------------------------
  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    const wanted = new Set(pins.map((p) => p.key))
    markers.current.forEach((marker, key) => { if (!wanted.has(key)) { marker.remove(); markers.current.delete(key) } })
    for (const pin of pins) {
      let marker = markers.current.get(pin.key)
      if (!marker) {
        marker = makeMarker(pinElement(pin.label, pin.kind), [pin.point.lon, pin.point.lat], true)
        marker.on('dragend', () => {
          const { lat, lng } = marker!.getLngLat()
          pinsRef.current.find((p) => p.key === pin.key)?.set(toDraft({ lat, lon: lng }))
        })
        marker.addTo(map)
        markers.current.set(pin.key, marker)
      } else {
        marker.setLngLat([pin.point.lon, pin.point.lat])
      }
      updatePin(marker.getElement(), pin.label, pin.kind, { onLand: landNow[pin.key] })
    }
    const line: Feature = {
      type: 'Feature', properties: {},
      geometry: { type: 'LineString', coordinates: pins.map((p) => [p.point.lon, p.point.lat]) },
    }
    if (map.isStyleLoaded()) setGeoJSON(map, 'course', line)
    else map.once('load', () => setGeoJSON(map, 'course', line))
  }, [pins, landNow])

  // --- which points are on land (debounced) ------------------------------------------------
  const pointsKey = JSON.stringify(pins.map((p) => [p.key, p.point.lat, p.point.lon]))
  useEffect(() => {
    if (pins.length === 0) return
    const timer = setTimeout(() => {
      api.checkPoints(pins.map((p) => p.point))
        .then((answer) => setOnLand(Object.fromEntries(pins.map((p, i) => [p.key, answer.points[i].on_land]))))
        .catch(() => setOnLand({}))
    }, 250)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pointsKey])

  const blocker = problem(course, landNow)

  function useDemo() {
    setCourse(FALMOUTH_DEMO)
    setError(null)
    const pts = [FALMOUTH_DEMO.start, ...FALMOUTH_DEMO.marks].map(toPoint).filter((p) => p !== null)
    const lons = pts.map((p) => p.lon), lats = pts.map((p) => p.lat)
    mapRef.current?.fitBounds([[Math.min(...lons), Math.min(...lats)], [Math.max(...lons), Math.max(...lats)]], { padding: 80, duration: 600, maxZoom: 14 })
  }

  async function start() {
    const startPoint = toPoint(course.start)
    const marks = course.marks.map(toPoint)
    const boat = boats.find((b) => b.id === boatId)
    if (!startPoint || marks.some((m) => !m) || !boat) return
    setStarting(true)
    setError(null)
    try {
      onStart(await api.createRace({ boat_id: boat.id, start: startPoint, marks: marks as Point[], opponent }), boat)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not start the race.')
      setStarting(false)
    }
  }

  return (
    <div className="setup">
      <CoursePanel
        boats={boats} boatId={boatId} onBoat={setBoatId}
        course={course} onCourse={setCourse} onLand={landNow}
        opponent={opponent} onOpponent={setOpponent} onDemo={useDemo}
      />
      <div className="setup__map">
        <div ref={container} className="map" aria-label="Map: click to place the start and the buoys" />
        {!toPoint(course.start) && (
          <p className="map-hint">Click the map to place your start. Each click after that adds a buoy.</p>
        )}
        <div className="start-bar">
          {(error ?? blocker) && <p className={error ? 'error' : 'start-bar__hint'} role="status">{error ?? blocker}</p>}
          <button className="btn btn--primary" disabled={!!blocker || starting} onClick={start}>
            {starting ? 'Fetching wind and coastline…' : 'Start race'}
          </button>
        </div>
      </div>
    </div>
  )
}
