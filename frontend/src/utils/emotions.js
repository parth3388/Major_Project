export const EMOTION_COLORS = {
  Happy: '#7667f8',
  Neutral: '#38bdf8',
  Sad: '#f59e0b',
  Angry: '#f87171',
  Fear: '#a78bfa',
  Fearful: '#a78bfa',
  Surprise: '#34d399',
  Surprised: '#34d399',
  Disgust: '#94a3b8',
  Calm: '#67e8f9',
}
export const emotionColor = (name) => EMOTION_COLORS[name] ?? '#c3bdfb'

export const KIND_LABELS = { face: 'Face Analysis', voice: 'Voice Analysis', multimodal: 'Multimodal' }

export const pct = (v, digits = 1) => `${(v * 100).toFixed(digits)}%`

export const formatDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function passwordStrength(pw) {
  let score = 0
  if (pw.length >= 8) score++
  if (pw.length >= 12) score++
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score++
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) score++
  if (!(/[A-Za-z]/.test(pw) && /\d/.test(pw))) score = Math.min(score, 1)
  const level = pw ? Math.max(1, Math.min(4, score)) : 0
  return { level, label: ['', 'Weak', 'Fair', 'Good', 'Strong'][level] }
}
