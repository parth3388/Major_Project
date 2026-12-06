// Single place that talks to the backend. Cookies carry the session (HttpOnly).
const BASE = import.meta.env.VITE_API_URL ?? ''

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'unknown', details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }

  /** Map of field name -> message for validation errors. */
  get fieldErrors() {
    const map = {}
    for (const d of Array.isArray(this.details) ? this.details : []) map[d.field] = d.message
    return map
  }
}

export const UNAUTHORIZED_EVENT = 'mindpulse:unauthorized'

export async function request(path, { method = 'GET', json, form, signal } = {}) {
  const headers = { 'X-Requested-With': 'MindPulse' } // CSRF guard expected by the API
  let body
  if (json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(json)
  } else if (form) {
    body = form
  }

  let response
  try {
    response = await fetch(`${BASE}/api${path}`, { method, headers, body, signal, credentials: 'include' })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Cannot reach the server. Check your connection and that the backend is running.', {
      code: 'network_error',
    })
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)

  if (!response.ok) {
    const err = data?.error
    // A 401 on a normal request means the session ended; let the app react once.
    if (response.status === 401 && !path.startsWith('/auth/')) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT))
    }
    throw new ApiError(err?.message || `Request failed (${response.status})`, {
      status: response.status,
      code: err?.code,
      details: err?.details,
    })
  }
  return data
}
