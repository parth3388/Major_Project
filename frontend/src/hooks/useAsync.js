import { useCallback, useEffect, useState } from 'react'

/**
 * Runs `fn(signal)` on mount and whenever `deps` change; exposes reload().
 * `loading` is derived (result key != current key), so no setState-in-effect flash.
 */
export function useAsync(fn, deps) {
  const [tick, setTick] = useState(0)
  const [settled, setSettled] = useState({ key: null, data: null, error: '' })
  const key = JSON.stringify([...deps, tick])

  useEffect(() => {
    const controller = new AbortController()
    fn(controller.signal)
      .then((data) => setSettled({ key, data, error: '' }))
      .catch((err) => {
        if (err.name !== 'AbortError') setSettled({ key, data: null, error: err.message })
      })
    return () => controller.abort()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { data: settled.data, error: settled.key === key ? settled.error : '', loading: settled.key !== key, reload }
}
