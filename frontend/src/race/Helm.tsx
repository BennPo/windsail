import { HeadingDial } from './HeadingDial'
import { compassPoint, degrees3 } from './format'

interface Props {
  heading: number            // where the boat points now
  target: number             // where the player wants it to point
  windFrom: number | null
  windKn: number | null
  beatAngle: number | null
  disabled: boolean
  onTarget: (degrees: number) => void
}

/** The compass and the steering dial in one, top right: north, the wind, the red no-sail wedge, and the heading. */
export function Helm({ heading, target, windFrom, windKn, beatAngle, disabled, onTarget }: Props) {
  return (
    <section className="helm panel" aria-label="Compass and steering">
      <HeadingDial heading={heading} target={target} windFrom={windFrom} beatAngle={beatAngle} disabled={disabled} onTarget={onTarget} />
      <p className="helm__text num">
        Steering {degrees3(target)}
        {windFrom !== null && <span className="helm__wind">Wind {Math.round(windKn ?? 0)} kn from {compassPoint(windFrom)}</span>}
      </p>
      <p className="helm__keys label">
        <kbd>←</kbd> <kbd>→</kbd> or <kbd>A</kbd> <kbd>D</kbd> to turn, <kbd>Shift</kbd> for fine
      </p>
    </section>
  )
}
