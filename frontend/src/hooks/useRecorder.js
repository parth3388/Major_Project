import { useCallback, useEffect, useRef, useState } from 'react'
import { blobToWavFile } from '../utils/wav'

export const MAX_SECONDS = 30
const MIN_SECONDS = 1

/** Microphone recording with a live input level (0..1) and a WAV File result. */
export function useRecorder(onFile) {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [level, setLevel] = useState(0)
  const [error, setError] = useState('')
  const refs = useRef({})

  const cleanup = useCallback(() => {
    const r = refs.current
    clearInterval(r.timer)
    cancelAnimationFrame(r.raf)
    r.stream?.getTracks().forEach((t) => t.stop())
    r.audioCtx?.close().catch(() => {})
    refs.current = {}
    setLevel(0)
    setRecording(false)
  }, [])

  const stop = useCallback(() => {
    const rec = refs.current.recorder
    if (rec && rec.state !== 'inactive') rec.stop()
  }, [])

  const start = useCallback(async () => {
    setError('')
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      return setError('Recording is not supported in this browser.')
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } })
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)()
      const analyser = audioCtx.createAnalyser()
      analyser.fftSize = 512
      audioCtx.createMediaStreamSource(stream).connect(analyser)
      const samples = new Uint8Array(analyser.fftSize)
      const tick = () => {
        analyser.getByteTimeDomainData(samples)
        let peak = 0
        for (const v of samples) peak = Math.max(peak, Math.abs(v - 128))
        setLevel(Math.min(1, peak / 90))
        refs.current.raf = requestAnimationFrame(tick)
      }

      const chunks = []
      const recorder = new MediaRecorder(stream)
      const startedAt = Date.now()
      recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      recorder.onstop = async () => {
        const elapsed = (Date.now() - startedAt) / 1000
        cleanup()
        if (elapsed < MIN_SECONDS) return setError('Recording too short. Speak for at least 1 second.')
        try {
          onFile(await blobToWavFile(new Blob(chunks, { type: recorder.mimeType }), `recording-${Date.now()}.wav`))
        } catch {
          setError('Could not process the recording. Please try again.')
        }
      }

      refs.current = { stream, audioCtx, recorder }
      recorder.start()
      setSeconds(0)
      setRecording(true)
      tick()
      refs.current.timer = setInterval(() => {
        setSeconds((s) => {
          if (s + 1 >= MAX_SECONDS) stop()
          return s + 1
        })
      }, 1000)
    } catch {
      cleanup()
      setError('Unable to access the microphone. Allow microphone permission in your browser and try again.')
    }
  }, [cleanup, onFile, stop])

  useEffect(() => () => {
    const rec = refs.current.recorder
    if (rec) rec.onstop = null // discard on unmount
    cleanup()
  }, [cleanup])

  return { recording, seconds, level, error, start, stop }
}
