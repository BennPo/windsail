import type { Results } from '../api/types'
import { clock } from './format'

interface Props { results: Results; opponent: boolean; onAgain: () => void; onNewCourse: () => void }

const NAMES: Record<string, string> = { player: 'You', computer: 'Computer' }

function headline(results: Results, opponent: boolean): string {
  if (!opponent) return results.winner ? 'You finished the course' : 'Race ended'
  if (results.winner === 'player') return 'You won'
  if (results.winner === 'computer') return 'The computer won'
  return 'Race ended'
}

/** The result of a race, over the map. */
export function ResultsCard({ results, opponent, onAgain, onNewCourse }: Props) {
  return (
    <div className="results-scrim">
      <section className="results panel" role="dialog" aria-modal="true" aria-labelledby="results-title">
        <h2 id="results-title">{headline(results, opponent)}</h2>
        <table className="results__table num">
          <thead>
            <tr><th scope="col">Boat</th><th scope="col">Time</th><th scope="col">Distance</th><th scope="col">Tacks</th><th scope="col">Groundings</th></tr>
          </thead>
          <tbody>
            {Object.entries(results.boats).map(([name, r]) => (
              <tr key={name}>
                <th scope="row">{NAMES[name] ?? name}</th>
                <td>{r.status === 'finished' ? clock(r.elapsed_s) : 'Did not finish'}</td>
                <td>{r.distance_nm.toFixed(1)} nm</td>
                <td>{r.tacks}</td>
                <td>{r.groundings}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="results__actions">
          <button className="btn btn--primary" autoFocus onClick={onAgain}>Race again</button>
          <button className="btn btn--secondary" onClick={onNewCourse}>New course</button>
        </div>
      </section>
    </div>
  )
}
