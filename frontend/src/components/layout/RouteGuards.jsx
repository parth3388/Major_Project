import { LoaderCircle } from 'lucide-react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'

function FullPageLoader() {
  return (
    <div className="page-loader" style={{ minHeight: '100vh' }} role="status" aria-label="Loading">
      <LoaderCircle className="spin" size={34} />
    </div>
  )
}

/** Only signed-in users. Remembers where they were headed. */
export function RequireAuth() {
  const { user, loading } = useAuth()
  const location = useLocation()
  if (loading) return <FullPageLoader />
  if (!user) return <Navigate to="/signin" replace state={{ from: location.pathname + location.search }} />
  return <Outlet />
}

/** Sign-in / sign-up pages: bounce signed-in users to the app. */
export function GuestOnly() {
  const { user, loading } = useAuth()
  if (loading) return <FullPageLoader />
  if (user) return <Navigate to="/" replace />
  return <Outlet />
}

export { FullPageLoader }
