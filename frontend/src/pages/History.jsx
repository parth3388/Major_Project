import { ChevronLeft, ChevronRight, History as HistoryIcon } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { analysesApi } from '../api/analyses'
import AnalysisTable from '../components/analysis/AnalysisTable'
import Alert from '../components/ui/Alert'
import EmptyState from '../components/ui/EmptyState'
import PageHeader from '../components/ui/PageHeader'
import Skeleton from '../components/ui/Skeleton'
import { useAsync } from '../hooks/useAsync'

const FILTERS = [
  { value: '', label: 'All' },
  { value: 'face', label: 'Face' },
  { value: 'voice', label: 'Voice' },
  { value: 'multimodal', label: 'Multimodal' },
]

export default function History() {
  const [kind, setKind] = useState('')
  const [page, setPage] = useState(1)
  const [actionError, setActionError] = useState('')
  const { data, error, loading, reload } = useAsync(
    (signal) => analysesApi.list({ page, pageSize: 10, kind: kind || undefined }, signal),
    [kind, page],
  )

  const remove = async (item) => {
    if (!window.confirm('Delete this analysis permanently?')) return
    setActionError('')
    try {
      await analysesApi.remove(item.id)
      if (data.items.length === 1 && page > 1) setPage(page - 1)
      else reload()
    } catch (err) {
      setActionError(err.message)
    }
  }

  return (
    <>
      <PageHeader title="Analysis History" subtitle="Everything you've analyzed, saved to your account" icon={HistoryIcon} />
      <div className="panel">
        <div className="toolbar">
          <div className="segmented" role="group" aria-label="Filter by type">
            {FILTERS.map((f) => (
              <button key={f.value} aria-pressed={kind === f.value} onClick={() => { setKind(f.value); setPage(1) }}>{f.label}</button>
            ))}
          </div>
          {data && <span className="field-hint">{data.total} {data.total === 1 ? 'record' : 'records'}</span>}
        </div>
        <Alert>{error || actionError}</Alert>
        {loading && !data ? (
          <Skeleton height={220} />
        ) : !data?.items.length ? (
          <EmptyState
            icon={HistoryIcon}
            title={kind ? 'Nothing in this category' : 'No history yet'}
            text={kind ? 'Try another filter.' : 'Your analyses will be listed here after you run one.'}
            action={!kind && <Link to="/face-analysis" className="btn btn-primary">Start an analysis</Link>}
          />
        ) : (
          <div style={{ opacity: loading ? 0.6 : 1, transition: 'opacity 0.2s' }}>
            <AnalysisTable items={data.items} onDelete={remove} />
            <div className="pager">
              <span>Page {data.page} of {data.pages}</span>
              <div className="btn-row">
                <button className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={15} /> Previous</button>
                <button className="btn btn-ghost btn-sm" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>Next <ChevronRight size={15} /></button>
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  )
}
