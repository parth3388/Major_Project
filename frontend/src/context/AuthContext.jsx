import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { authApi } from '../api/auth'
import { UNAUTHORIZED_EVENT } from '../api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true) // true until the first /me check finishes

  useEffect(() => {
    let active = true
    authApi
      .me()
      .then((u) => active && setUser(u))
      .catch(() => active && setUser(null))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [])

  // Any API call that comes back 401 means the session ended: drop to signed-out state.
  useEffect(() => {
    const onExpired = () => setUser(null)
    window.addEventListener(UNAUTHORIZED_EVENT, onExpired)
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onExpired)
  }, [])

  const signIn = useCallback(async (payload) => setUser(await authApi.signIn(payload)), [])
  // Returns the API result; the user is only signed in when no email verification is required.
  const signUp = useCallback(async (payload) => {
    const res = await authApi.signUp(payload)
    if (!res.verification_required) setUser(res.user)
    return res
  }, [])
  const signOut = useCallback(async () => {
    try {
      await authApi.signOut()
    } finally {
      setUser(null)
    }
  }, [])

  const updateProfile = useCallback(async (name) => setUser(await authApi.updateProfile(name)), [])

  const value = useMemo(
    () => ({ user, loading, signIn, signUp, signOut, updateProfile }),
    [user, loading, signIn, signUp, signOut, updateProfile],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
