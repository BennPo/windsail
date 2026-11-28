import { useRef } from 'react'
import { degrees3 } from './format'

interface Props {
  heading: number            // where the boat points now
  target: number             // where the player wants it to point
  windFrom: number | null    // true wind direction (where it comes from)
  beatAngle: number | null   // the no-sail zone reaches this far either side of the wind
  disabled: boolean
  onTarget: (degrees: number) => void
}

const C = 112, R = 88                                   // centre and ring radius of the 224 px drawing
const rad = (deg: number) => (deg * Math.PI) / 180
const at = (deg: number, r: number): [number, number] => [C + r * Math.sin(rad(deg)), C - r * Math.cos(rad(deg))]
const xy = (p: [number, number]) => `${p[0].toFixed(1)},${p[1].toFixed(1)}`

/** A compass dial: drag it to set the heading to steer. The red wedge is where the boat cannot sail. */
export function HeadingDial({ heading, target, windFrom, beatAngle, disabled, onTarget }: Props) {
  const svg = useRef<SVGSVGElement>(null)

  const setFromPointer = (event: React.PointerEvent) => {
    if (disabled || !svg.current) return
    const box = svg.current.getBoundingClientRect()
    const dx = event.clientX - (box.left + box.width / 2), dy = event.clientY - (box.top + box.height / 2)
    onTarget((Math.atan2(dx, -dy) * 180) / Math.PI + 360)
  }

  const wedge = windFrom !== null && beatAngle !== null
    ? `M${xy([C, C])} L${xy(at(windFrom - beatAngle, R - 2))} A${R - 2},${R - 2} 0 0 1 ${xy(at(windFrom + beatAngle, R - 2))} Z`
    : null

  return (
    <svg
      ref={svg} className={`dial${disabled ? ' dial--off' : ''}`} viewBox="0 0 224 224" role="slider" tabIndex={0}
      aria-label="Heading to steer, in degrees. Use the arrow keys, or drag the dial."
      aria-valuemin={0} aria-valuemax={359} aria-valuenow={Math.round(target) % 360}
      aria-valuetext={`${degrees3(target)}, the boat points ${degrees3(heading)}`}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); setFromPointer(e) }}
      onPointerMove={(e) => { if (e.buttons) setFromPointer(e) }}
    >
      <circle cx={C} cy={C} r={R} className="dial__ring" />
      {wedge && <path d={wedge} className="dial__nosail" />}
      {Array.from({ length: 36 }, (_, i) => i * 10).map((deg) => (
        <line key={deg} className="dial__tick" x1={at(deg, R)[0]} y1={at(deg, R)[1]}
          x2={at(deg, R - (deg % 90 === 0 ? 12 : deg % 30 === 0 ? 8 : 4))[0]} y2={at(deg, R - (deg % 90 === 0 ? 12 : deg % 30 === 0 ? 8 : 4))[1]} />
      ))}
      {([['N', 0], ['E', 90], ['S', 180], ['W', 270]] as const).map(([label, deg]) => (
        <text key={label} className="dial__letter" x={at(deg, R - 24)[0]} y={at(deg, R - 24)[1]} textAnchor="middle" dominantBaseline="central">{label}</text>
      ))}
      {windFrom !== null && (
        <g className="dial__wind" aria-hidden="true">
          <line x1={at(windFrom, R + 22)[0]} y1={at(windFrom, R + 22)[1]} x2={at(windFrom, R + 6)[0]} y2={at(windFrom, R + 6)[1]} />
          <polygon points={`${xy(at(windFrom, R + 3))} ${xy(at(windFrom - 4, R + 13))} ${xy(at(windFrom + 4, R + 13))}`} />
        </g>
      )}
      <polygon className="dial__target" points={`${xy(at(target, R + 1))} ${xy(at(target - 5, R + 14))} ${xy(at(target + 5, R + 14))}`} aria-hidden="true" />
      <g aria-hidden="true">
        <line className="dial__needle" x1={C} y1={C} x2={at(heading, R - 14)[0]} y2={at(heading, R - 14)[1]} />
        <polygon className="dial__head" points={`${xy(at(heading, R - 4))} ${xy(at(heading - 5, R - 18))} ${xy(at(heading + 5, R - 18))}`} />
        <circle cx={C} cy={C} r="5" className="dial__hub" />
      </g>
    </svg>
  )
}
