import { compassPoint } from './format'

interface Props { windFrom: number | null; windKn: number | null }

const rad = (deg: number) => (deg * Math.PI) / 180

/** North is always up on this map. The arrow shows where the wind is going. */
export function Compass({ windFrom, windKn }: Props) {
  const to = windFrom === null ? null : windFrom + 180
  const tip = to === null ? null : [48 + 30 * Math.sin(rad(to)), 48 - 30 * Math.cos(rad(to))]
  const tail = to === null ? null : [48 - 22 * Math.sin(rad(to)), 48 + 22 * Math.cos(rad(to))]
  return (
    <div className="compass panel" role="img"
      aria-label={windFrom === null ? 'Compass, north is up' : `Compass, north is up. Wind ${Math.round(windKn ?? 0)} knots from the ${compassPoint(windFrom)}`}>
      <svg viewBox="0 0 96 96" aria-hidden="true">
        <ellipse cx="48" cy="48" rx="40" ry="44" className="compass__ring" />
        <line x1="48" y1="10" x2="48" y2="86" className="compass__axis" />
        <line x1="12" y1="48" x2="84" y2="48" className="compass__axis" />
        <text x="48" y="9" textAnchor="middle" className="compass__letter">N</text>
        <text x="48" y="94" textAnchor="middle" className="compass__letter">S</text>
        <text x="5" y="52" textAnchor="middle" className="compass__letter">W</text>
        <text x="91" y="52" textAnchor="middle" className="compass__letter">E</text>
        {tip && tail && (
          <g className="compass__wind">
            <line x1={tail[0]} y1={tail[1]} x2={tip[0]} y2={tip[1]} />
            <polygon points={`${tip[0]},${tip[1]} ${48 + 18 * Math.sin(rad(to! - 18))},${48 - 18 * Math.cos(rad(to! - 18))} ${48 + 18 * Math.sin(rad(to! + 18))},${48 - 18 * Math.cos(rad(to! + 18))}`} />
          </g>
        )}
      </svg>
      {windFrom !== null && <p className="compass__text num">{Math.round(windKn ?? 0)} kn from {compassPoint(windFrom)}</p>}
    </div>
  )
}
