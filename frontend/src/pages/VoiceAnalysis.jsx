import { LoaderCircle, Mic } from 'lucide-react'
import { useState } from 'react'
import { analysesApi } from '../api/analyses'
import AudioPicker from '../components/analysis/AudioPicker'
import ResultPanel from '../components/analysis/ResultPanel'
import Alert from '../components/ui/Alert'
import PageHeader from '../components/ui/PageHeader'

export default function VoiceAnalysis() {
  const [audio, setAudio] = useState(null)
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')

  const analyze = async () => {
    setLoading(true)
    setError('')
    setResult(null)
    try {
      setResult(await analysesApi.voice(audio))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <PageHeader title="Voice Analysis" subtitle="Estimate emotion categories from vocal signals" icon={Mic} />
      <div className="workspace">
        <div className="panel">
          <div className="panel-header"><div><h3>Audio input</h3><p>Record live or upload a short voice clip</p></div></div>
          <AudioPicker file={audio} onChange={(f) => { setAudio(f); setResult(null); setError('') }} />
          <div style={{ marginTop: 16 }}>
            <Alert>{error}</Alert>
            <button className="btn btn-primary" onClick={analyze} disabled={loading || !audio}>
              {loading ? <LoaderCircle size={17} className="spin" /> : <Mic size={17} />}
              {loading ? 'Analyzing…' : 'Analyze voice'}
            </button>
          </div>
        </div>
        <ResultPanel result={result} loading={loading} emptyText="Record or upload audio and analyze it to see results. Results are saved to your history." />
      </div>
    </>
  )
}
