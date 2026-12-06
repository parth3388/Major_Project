import { request } from './client'

export const analysesApi = {
  list: ({ page = 1, pageSize = 10, kind } = {}, signal) => {
    const q = new URLSearchParams({ page, page_size: pageSize })
    if (kind) q.set('kind', kind)
    return request(`/analyses?${q}`, { signal })
  },
  stats: (signal) => request('/analyses/stats', { signal }),
  remove: (id) => request(`/analyses/${id}`, { method: 'DELETE' }),
  face: (blob) => {
    const form = new FormData()
    form.append('file', blob, 'face_capture.jpg')
    return request('/predict/face', { method: 'POST', form })
  },
  voice: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('/predict/audio', { method: 'POST', form })
  },
  multimodal: (faceBlob, audioFile) => {
    const form = new FormData()
    form.append('face_file', faceBlob, 'face_capture.jpg')
    form.append('audio_file', audioFile)
    return request('/predict/multimodal', { method: 'POST', form })
  },
}
