import { FileAudio, Mic, Square, Upload, X } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { MAX_SECONDS, useRecorder } from '../../hooks/useRecorder'
import Alert from '../ui/Alert'

const fmt = (s) => `0:${String(s).padStart(2, '0')}`

/** Audio input: record live from the microphone, or upload a file. Always yields a File. */
export default function AudioPicker({ file, onChange, accept = 'audio/*', hint = 'WAV recommended · up to 15 MB' }) {
  const [mode, setMode] = useState('record')
  const recorder = useRecorder(onChange)
  const url = useMemo(() => (file ? URL.createObjectURL(file) : null), [file])
  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  return (
    <div>
      <div className="segmented" role="group" aria-label="Audio source" style={{ marginBottom: 14 }}>
        <button type="button" aria-pressed={mode === 'record'} onClick={() => setMode('record')}>Record live</button>
        <button type="button" aria-pressed={mode === 'upload'} onClick={() => setMode('upload')} disabled={recorder.recording}>Upload file</button>
      </div>

      {mode === 'record' ? (
        <div className="recorder">
          <div className={`rec-orb ${recorder.recording ? 'live' : ''}`} style={{ '--level': recorder.level }}>
            <Mic size={30} />
          </div>
          <div className="rec-time" aria-live="off">{recorder.recording ? `${fmt(recorder.seconds)} / ${fmt(MAX_SECONDS)}` : 'Ready to record'}</div>
          <div className="rec-meter" aria-hidden="true"><span style={{ width: `${recorder.level * 100}%` }} /></div>
          {recorder.recording ? (
            <button type="button" className="btn btn-danger" onClick={recorder.stop}><Square size={16} /> Stop recording</button>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => { onChange(null); recorder.start() }}>
              <Mic size={16} /> {file ? 'Record again' : 'Start recording'}
            </button>
          )}
          <small className="field-hint">Speak naturally for 3–10 seconds · max {MAX_SECONDS} s</small>
          <Alert>{recorder.error}</Alert>
        </div>
      ) : (
        <label className="dropzone" style={{ position: 'relative' }}>
          <Upload size={26} />
          <strong>Choose an audio file</strong>
          <small>{hint}</small>
          <input type="file" accept={accept} onChange={(e) => onChange(e.target.files[0] || null)} />
        </label>
      )}

      {file && (
        <>
          <div className="file-chip">
            <FileAudio size={18} />
            <span>{file.name}</span>
            <button type="button" className="icon-btn" onClick={() => onChange(null)} aria-label="Remove audio"><X size={16} /></button>
          </div>
          <audio className="audio-player" controls src={url} />
        </>
      )}
    </div>
  )
}
