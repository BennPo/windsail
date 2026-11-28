import { useCallback, useEffect, useRef, useState } from 'react'
import type { LatLon, RaceState, Results } from '../api/types'
import { LiveRace } from '../api/live'

/**
 * The live race connection. The latest state also goes into a ref so the 60 fps map loop can read it
 * without waiting for React; React state is for the panels, which only need about 10 updates a second.
 */
export function useRace(raceId: string) {
  const [state, setState] = useState<RaceState | null>(null)
  const [results, setResults] = useState<Results | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [generation, setGeneration] = useState(0)
  const live = useRef<LiveRace | null>(null)
  const latest = useRef<RaceState | null>(null)
  const tracks = useRef<Record<string, LatLon[]>>({})
  const finished = useRef(false)

  useEffect(() => {
    latest.current = null
    tracks.current = {}
    finished.current = false
    const race = new LiveRace(
      raceId,
      (message) => {
        if (message.type === 'state') {
          for (const [name, points] of Object.entries(message.tracks)) (tracks.current[name] ??= []).push(...points)
          latest.current = message
          setState(message)
        } else if (message.type === 'finished') {
          finished.current = true
          setResults(message)
        } else {
          setError(message.message)
        }
      },
      () => { if (!finished.current) setError('The connection to the race was lost.') },
    )
    live.current = race
    return () => { race.close(); live.current = null }
  }, [raceId, generation])

  /** Open a fresh connection (after "Race again", or to recover a lost one), starting from a clean slate. */
  const reconnect = useCallback(() => {
    setState(null)
    setResults(null)
    setError(null)
    setGeneration((g) => g + 1)
  }, [])

  return { state, results, error, live, latest, tracks, reconnect, clearError: () => setError(null) }
}
