import { WIND_MAX, WIND_RAMP } from '../map/windShading'

interface Props { range: { lo: number; hi: number } | null; streaks: boolean; onStreaks: (on: boolean) => void; reducedMotion: boolean }

const gradient = `linear-gradient(to right, ${WIND_RAMP.map(([kn, [r, g, b]]) => `rgb(${r} ${g} ${b}) ${(kn / WIND_MAX) * 100}%`).join(', ')})`

/** What the sea colours mean, and the switch for the animated streaks. */
export function WindLegend({ range, streaks, onStreaks, reducedMotion }: Props) {
  const low = range?.lo ?? 0, high = range?.hi ?? WIND_MAX
  return (
    <section className="legend panel" aria-label="Wind legend">
      <p className="label">Wind speed, knots. Darker sea means more wind.</p>
      <div className="legend__bar" style={{ background: gradient }} role="img"
        aria-label={`Pale blue for ${low} knots to deep navy for ${high} knots`} />
      <div className="legend__scale num" aria-hidden="true">
        {[0, 1, 2, 3].map((i) => <span key={i}>{Math.round(low + ((high - low) * i) / 3)}</span>)}
      </div>
      {!reducedMotion && (
        <label className="legend__toggle">
          <input type="checkbox" checked={streaks} onChange={(e) => onStreaks(e.target.checked)} />
          <span>Show wind streaks</span>
        </label>
      )}
    </section>
  )
}
