import { useEffect, useState } from 'react'
import { api } from './api/client'
import type { BoatInfo, RaceInfo } from './api/types'
import { RaceScreen } from './race/RaceScreen'
import { SetupScreen } from './setup/SetupScreen'

interface Active { race: RaceInfo; boat: BoatInfo }

export default function App() {
  const [boats, setBoats] = useState<BoatInfo[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [active, setActive] = useState<Active | null>(null)

  useEffect(() => {
    api.boats().then(setBoats).catch((e: Error) => setLoadError(e.message))
  }, [])

  if (active) {
    return <RaceScreen race={active.race} boat={active.boat} onNewCourse={() => setActive(null)} />
  }
  if (loadError) {
    return (
      <main className="splash">
        <h1>WindSail</h1>
        <p className="error" role="alert">{loadError}</p>
        <button className="btn btn--primary" onClick={() => location.reload()}>Try again</button>
      </main>
    )
  }
  if (!boats) return <main className="splash"><h1>WindSail</h1><p className="muted">Loading boats…</p></main>
  return <SetupScreen boats={boats} onStart={(race, boat) => setActive({ race, boat })} />
}
