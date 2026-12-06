import { Brain } from 'lucide-react'
import { pct } from '../../utils/emotions'
import EmptyState from '../ui/EmptyState'
import ScoreBars from './ScoreBars'

const DISCLAIMER =
  "These are model estimates of visible or audible patterns. They don't establish a person's actual emotional state and are not a clinical assessment."

export default function ResultPanel({ result, loading, emptyText }) {
  return (
    <div className="panel" aria-live="polite">
      <div className="panel-header">
        <div>
          <h3>Analysis Results</h3>
          <p>Model prediction output</p>
        </div>
      </div>
      {loading ? (
        <div className="empty"><div className="empty-icon"><Brain size={28} className="spin" /></div><h3>Analyzing…</h3><p>This usually takes a few seconds.</p></div>
      ) : !result ? (
        <EmptyState icon={Brain} title="No analysis yet" text={emptyText} />
      ) : (
        <>
          <div className="result-head">
            <small>Predicted category</small>
            <h2>{result.prediction}</h2>
            <span className="status-pill">Model score {pct(result.confidence)}</span>
          </div>
          {result.details?.individual_predictions && (
            <div className="chip-row">
              <span className="tag">Face: {result.details.individual_predictions.face}</span>
              <span className="tag">Voice: {result.details.individual_predictions.audio}</span>
            </div>
          )}
          <ScoreBars scores={result.scores} />
          <p className="disclaimer">{DISCLAIMER}</p>
        </>
      )}
    </div>
  )
}
