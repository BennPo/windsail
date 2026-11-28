import { SPEEDS, type Speed } from '../api/live'
import type { RaceState } from '../api/types'
import { HeadingDial } from './HeadingDial'
import { clock, compassPoint, degrees3, forecastTime, turn } from './format'

interface Props {
  state: RaceState | null
  target: number
  follow: boolean
  onTarget: (degrees: number) => void
  onSpeed: (speed: Speed) => void
  onPause: () => void
  onResume: () => void
  onFollow: () => void
  onWholeCourse: () => void
  onReset: () => void
  onEnd: () => void
}

function Stat({ label, value, unit }: { label: string; value: string; unit?: string }) {
  return (
    <div className="stat">
      <dt className="label">{label}</dt>
      <dd className="num">{value}{unit && <span className="stat__unit"> {unit}</span>}</dd>
    </div>
  )
}

export function ControlsPanel({ state, target, follow, onTarget, onSpeed, onPause, onResume, onFollow, onWholeCourse, onReset, onEnd }: Props) {
  const me = state?.boats.player
  const rival = state?.boats.computer
  const racing = !!state && !state.done
  const side = me && me.twd !== null ? (turn(me.heading, me.twd) >= 0 ? 'starboard' : 'port') : null
  const inIrons = !!me && me.twa !== null && me.beat_angle !== null && me.twa < me.beat_angle - 0.5

  return (
    <aside className="controls panel" aria-label="Race controls">
      <header className="controls__head">
        <h2>Race</h2>
        <p className="num" aria-live="off">{state ? clock(state.t) : '0:00:00'}</p>
      </header>
      {state && <p className="label">Forecast wind for {forecastTime(state.epoch)}</p>}

      <HeadingDial
        heading={me?.heading ?? 0} target={target} windFrom={me?.twd ?? null} beatAngle={me?.beat_angle ?? null}
        disabled={!racing} onTarget={onTarget}
      />
      <p className="controls__target label">
        Steering {degrees3(target)}. Use <kbd>←</kbd> <kbd>→</kbd> or <kbd>A</kbd> <kbd>D</kbd>, hold <kbd>Shift</kbd> for fine steering.
      </p>

      {me && (
        <dl className="stats">
          <Stat label="Speed" value={me.speed.toFixed(1)} unit="kn" />
          <Stat label="Heading" value={degrees3(me.heading)} />
          <Stat label="Wind angle" value={me.twa === null ? '–' : `${Math.round(me.twa)}°`} unit={side ?? undefined} />
          <Stat label="Wind" value={me.tws === null ? '–' : me.tws.toFixed(0)} unit={me.twd === null ? 'kn' : `kn from ${compassPoint(me.twd)}`} />
          <Stat label="Next buoy" value={me.status === 'finished' ? 'Done' : `${me.next_mark + 1} of ${state!.marks_total}`} />
          <Stat label="To go" value={me.dist_to_mark_nm === null ? '–' : me.dist_to_mark_nm.toFixed(2)} unit="nm" />
        </dl>
      )}

      {me?.blocked && <p className="notice" role="status">Aground. Turn away from the shore to sail on.</p>}
      {inIrons && !me?.blocked && <p className="notice" role="status">Head to wind: you cannot sail here. Turn away from the wind.</p>}
      {me && me.status === 'out_of_area' && <p className="notice" role="status">{me.reason}</p>}

      {rival && (
        <p className="rival num">
          <span className="rival__dot" aria-hidden="true" /> Computer: buoy {Math.min(rival.next_mark + 1, state!.marks_total)} of {state!.marks_total}
          {rival.dist_to_mark_nm !== null && `, ${rival.dist_to_mark_nm.toFixed(2)} nm to go`}
          {rival.status === 'finished' && ', finished'}
        </p>
      )}

      <div className="group" role="group" aria-label="Time speed">
        {SPEEDS.map((s) => (
          <button key={s} className="btn btn--secondary" aria-pressed={state?.scale === s} onClick={() => onSpeed(s)}>×{s}</button>
        ))}
      </div>
      <button className="btn btn--primary" disabled={!racing} onClick={state?.paused ? onResume : onPause}>
        {state?.paused ? 'Resume' : 'Pause'}
      </button>

      <div className="group" role="group" aria-label="Camera">
        <button className="btn btn--secondary" aria-pressed={follow} onClick={onFollow}>Follow boat</button>
        <button className="btn btn--secondary" onClick={onWholeCourse}>Whole course</button>
      </div>

      <footer className="controls__foot">
        <button className="btn btn--secondary" onClick={onReset}>Reset</button>
        <button className="btn btn--secondary" disabled={!racing} onClick={onEnd}>End race</button>
      </footer>
    </aside>
  )
}
