import type { BoatInfo } from '../api/types'
import { blank, type Course, type Draft } from './course'

interface Props {
  boats: BoatInfo[]
  boatId: string
  onBoat: (id: string) => void
  course: Course
  onCourse: (updater: (c: Course) => Course) => void
  onLand: Record<string, boolean>
  opponent: boolean
  onOpponent: (on: boolean) => void
  onDemo: () => void
}

function CoordFields({ label, draft, bad, onChange, onRemove, removeLabel }: {
  label: string; draft: Draft; bad: boolean
  onChange: (d: Draft) => void; onRemove?: () => void; removeLabel?: string
}) {
  const id = label.replace(/\W+/g, '-').toLowerCase()
  return (
    <div className="coords">
      <div className="field">
        <label className="label" htmlFor={`${id}-lat`}>{label} latitude</label>
        <input id={`${id}-lat`} inputMode="decimal" autoComplete="off" value={draft.lat} aria-invalid={bad}
          placeholder="50.44000" onChange={(e) => onChange({ ...draft, lat: e.target.value })} />
      </div>
      <div className="field">
        <label className="label" htmlFor={`${id}-lon`}>{label} longitude</label>
        <input id={`${id}-lon`} inputMode="decimal" autoComplete="off" value={draft.lon} aria-invalid={bad}
          placeholder="-3.52000" onChange={(e) => onChange({ ...draft, lon: e.target.value })} />
      </div>
      {onRemove && (
        <button className="btn btn--secondary btn--icon" aria-label={removeLabel} onClick={onRemove}>✕</button>
      )}
    </div>
  )
}

export function CoursePanel({ boats, boatId, onBoat, course, onCourse, onLand, opponent, onOpponent, onDemo }: Props) {
  const boat = boats.find((b) => b.id === boatId)
  return (
    <aside className="setup__panel" aria-label="Race setup">
      <header>
        <h1>WindSail</h1>
        <p className="muted">Sail a real boat through real forecast wind on a real coastline, anywhere on Earth.</p>
      </header>

      <section aria-labelledby="boat-heading">
        <h2 id="boat-heading">Boat selection</h2>
        {boat && <img className="boat-image" src={boat.image} alt={`${boat.name}, seen from above`} />}
        <div className="field">
          <label className="label" htmlFor="boat-name">Boat name</label>
          <select id="boat-name" value={boatId} onChange={(e) => onBoat(e.target.value)}>
            {boats.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
          </select>
        </div>
      </section>

      <section aria-labelledby="course-heading">
        <h2 id="course-heading">Course</h2>
        <CoordFields label="Start" draft={course.start} bad={!!onLand.start}
          onChange={(d) => onCourse((c) => ({ ...c, start: d }))} />
        {course.marks.map((m, i) => (
          <CoordFields key={i} label={`Buoy ${i + 1}`} draft={m} bad={!!onLand[`m${i}`]}
            removeLabel={`Remove buoy ${i + 1}`}
            onChange={(d) => onCourse((c) => ({ ...c, marks: c.marks.map((x, j) => (j === i ? d : x)) }))}
            onRemove={() => onCourse((c) => ({ ...c, marks: c.marks.filter((_, j) => j !== i) }))} />
        ))}
        <div className="row">
          <button className="btn btn--secondary" onClick={() => onCourse((c) => ({ ...c, marks: [...c.marks, blank()] }))}>
            Add buoy
          </button>
          <button className="btn btn--secondary" onClick={onDemo}>Brixham demo</button>
        </div>
        <p className="label">Buoys are rounded in order. The last buoy is the finish.</p>
      </section>

      <label className="toggle">
        <input type="checkbox" checked={opponent} onChange={(e) => onOpponent(e.target.checked)} />
        <span>Race a computer sailor</span>
      </label>
    </aside>
  )
}
