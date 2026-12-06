import { LoaderCircle, ScanFace } from 'lucide-react'
import { useState } from 'react'
import { analysesApi } from '../api/analyses'
import CameraPanel from '../components/analysis/CameraPanel'
import ResultPanel from '../components/analysis/ResultPanel'
import Alert from '../components/ui/Alert'
import PageHeader from '../components/ui/PageHeader'
import { useCamera } from '../hooks/useCamera'

export default function FaceAnalysis() {
  const camera = useCamera()
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const analyze = async () => {
    setLoading(true)
    setError('')
    setResult(null)
    try {
      setResult(await analysesApi.face(await camera.capture()))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <PageHeader title="Face Analysis" subtitle="Estimate facial expression categories from your webcam" icon={ScanFace} />
      <div className="workspace">
        <div>
          <CameraPanel camera={camera}>
            <button className="btn btn-primary" onClick={analyze} disabled={loading}>
              {loading ? <LoaderCircle size={17} className="spin" /> : <ScanFace size={17} />}
              {loading ? 'Analyzing…' : 'Capture & analyze'}
            </button>
          </CameraPanel>
          <div style={{ marginTop: 16 }}>
            <Alert>{camera.error || error}</Alert>
          </div>
        </div>
        <ResultPanel result={result} loading={loading} emptyText="Start your camera and capture an image to see results. Results are saved to your history." />
      </div>
    </>
  )
}
