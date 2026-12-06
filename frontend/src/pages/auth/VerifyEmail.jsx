import { LoaderCircle } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { authApi } from '../../api/auth'
import AuthLayout from '../../components/layout/AuthLayout'
import Alert from '../../components/ui/Alert'

export default function VerifyEmail() {
  const token = useSearchParams()[0].get('token') || ''
  const [state, setState] = useState(token ? { status: 'loading' } : { status: 'error', message: 'This link is missing its token.' })

  // One request per mount: the token is single-use, and StrictMode runs effects twice in dev.
  const request = useRef(null)

  useEffect(() => {
    if (!token) return
    let active = true
    request.current ??= authApi.verifyEmail(token)
    request.current
      .then(() => active && setState({ status: 'ok' }))
      .catch((err) => active && setState({ status: 'error', message: err.message }))
    return () => {
      active = false
    }
  }, [token])

  return (
    <AuthLayout title="Email verification" subtitle="Confirming your email address." footer={<Link to="/signin">Go to sign in</Link>}>
      {state.status === 'loading' && <div className="page-loader"><LoaderCircle className="spin" size={30} /></div>}
      {state.status === 'ok' && <Alert type="success">Your email is verified. You can now sign in.</Alert>}
      {state.status === 'error' && <Alert>{state.message}</Alert>}
    </AuthLayout>
  )
}
