import { pct } from '../../utils/emotions'

export default function ScoreBars({ scores }) {
  const entries = Object.entries(scores).sort((a, b) => b[1] - a[1])
  return (
    <div>
      {entries.map(([name, score], i) => (
        <div className="bar-row" key={name}>
          <div className={`bar-label ${i === 0 ? 'top' : ''}`}>
            <span>{name}</span>
            <span>{pct(score)}</span>
          </div>
          <div className="bar-track" role="presentation">
            <div className={`bar-fill ${i === 0 ? 'top' : ''}`} style={{ width: `${Math.max(0, Math.min(100, score * 100))}%` }} />
          </div>
        </div>
      ))}
    </div>
  )
}
