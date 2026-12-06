import { Camera, Layers, LoaderCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { analysesApi } from '../api/analyses'
import AudioPicker from '../components/analysis/AudioPicker'
import CameraPanel from '../components/analysis/CameraPanel'
import ResultPanel from '../components/analysis/ResultPanel'
import Alert from '../components/ui/Alert'
import PageHeader from '../components/ui/PageHeader'
import { useCamera } from '../hooks/useCamera'

export default function MultimodalAnalysis() {
  const camera = useCamera()
  const [face, setFace] = useState(null) // { blob, url }
  const [audio, setAudio] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => () => face && URL.revokeObjectURL(face.url), [face])

  const capture = async () => {
    setError('')
    try {
      const blob = await camera.capture()
      setFace({ blob, url: URL.createObjectURL(blob) })
      setResult(null)
    } catch (err) {
      setError(err.message)
    }
  }

  const analyze = async () => {
    setLoading(true)
    setError('')
    setResult(null)
    try {
      setResult(await analysesApi.multimodal(face.blob, audio))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <PageHeader title="Multimodal Analysis" subtitle="Combine facial and vocal signals in one estimate" icon={Layers} />
      <div className="workspace steps">
        <div className="stack">
          <CameraPanel camera={camera} title="Face capture" subtitle="Capture a clear photo of your face" snapshot={face?.url}>
            <button className="btn btn-primary" onClick={capture}><Camera size={17} /> {face ? 'Retake' : 'Capture face'}</button>
          </CameraPanel>
          <div className="panel">
            <div className="panel-header"><div><h3>Audio input</h3><p>Upload a short voice recording</p></div></div>
            <AudioPicker file={audio} onChange={(f) => { setAudio(f); setResult(null) }} hint="Recorded audio is sent as WAV · up to 15 MB" />
          </div>
          <div>
            <Alert>{camera.error || error}</Alert>
            <button className="btn btn-primary btn-block" onClick={analyze} disabled={loading || !face || !audio}>
              {loading ? <LoaderCircle size={17} className="spin" /> : <Layers size={17} />}
              {loading ? 'Analyzing…' : 'Analyze face + voice'}
            </button>
            {(!face || !audio) && <p className="field-hint" style={{ marginTop: 8 }}>Capture a face image and choose an audio file to continue.</p>}
          </div>
        </div>
        <ResultPanel result={result} loading={loading} emptyText="Provide both a face capture and a voice recording to see a combined result." />
      </div>
    </>
  )
}
