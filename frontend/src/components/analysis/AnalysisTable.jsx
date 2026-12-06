import { Trash2 } from 'lucide-react'
import { KIND_LABELS, formatDate, pct } from '../../utils/emotions'

export default function AnalysisTable({ items, onDelete }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Type</th><th>Result</th><th>Score</th><th>Date &amp; time</th>
            {onDelete && <th><span className="sr-only">Actions</span></th>}
          </tr>
        </thead>
        <tbody>
          {items.map((a) => (
            <tr key={a.id}>
              <td>{KIND_LABELS[a.kind]}</td>
              <td><span className={`tag tag-${a.prediction.toLowerCase()}`}>{a.prediction}</span></td>
              <td>{pct(a.confidence, 0)}</td>
              <td>{formatDate(a.created_at)}</td>
              {onDelete && (
                <td style={{ textAlign: 'right' }}>
                  <button className="icon-btn" onClick={() => onDelete(a)} aria-label={`Delete ${KIND_LABELS[a.kind]} from ${formatDate(a.created_at)}`}>
                    <Trash2 size={17} />
                  </button>
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
