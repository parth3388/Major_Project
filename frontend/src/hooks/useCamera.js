import { useCallback, useEffect, useRef, useState } from 'react'

/** Webcam access + JPEG capture, shared by Face and Multimodal pages. */
export function useCamera() {
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const [active, setActive] = useState(false)
  const [error, setError] = useState('')

  const stop = useCallback(() => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    if (videoRef.current) videoRef.current.srcObject = null
    setActive(false)
  }, [])

  const start = useCallback(async () => {
    setError('')
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
        audio: false,
      })
      streamRef.current = stream
      videoRef.current.srcObject = stream
      await videoRef.current.play()
      setActive(true)
    } catch {
      releaseStream(streamRef)
      setError('Unable to access the camera. Allow camera permission in your browser and try again.')
    }
  }, [])

  const capture = useCallback(
    () =>
      new Promise((resolve, reject) => {
        const video = videoRef.current
        if (!video || !video.videoWidth) return reject(new Error('Start the camera first.'))
        const canvas = document.createElement('canvas')
        canvas.width = video.videoWidth
        canvas.height = video.videoHeight
        canvas.getContext('2d').drawImage(video, 0, 0)
        canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('Could not capture the image.'))), 'image/jpeg', 0.9)
      }),
    [],
  )

  useEffect(() => stop, [stop]) // release the camera on unmount

  return { videoRef, active, error, start, stop, capture }
}

function releaseStream(ref) {
  ref.current?.getTracks().forEach((t) => t.stop())
  ref.current = null
}
