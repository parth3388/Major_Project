import { LoaderCircle, LogIn, MailWarning } from 'lucide-react'
import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../../components/layout/AuthLayout'
import Alert from '../../components/ui/Alert'
import Field from '../../components/ui/Field'
import Modal from '../../components/ui/Modal'
import PasswordInput from '../../components/ui/PasswordInput'
import { authApi } from '../../api/auth'
import { useAuth } from '../../context/AuthContext'

export default function SignIn() {
  const { signIn } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: '', password: '', remember_me: false })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [loading, setLoading] = useState(false)
  const [unverified, setUnverified] = useState(false)
  const [resent, setResent] = useState('')

  const set = (key) => (e) => {
    setErrors((er) => ({ ...er, [key]: undefined }))
    setForm((f) => ({ ...f, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  }

  const [resending, setResending] = useState(false)
  const resend = async () => {
    setResending(true)
    try {
      setResent((await authApi.resendVerification(form.email)).message)
    } catch (err) {
      setResent(err.message)
    } finally {
      setResending(false)
    }
  }
  const closeModal = () => { setUnverified(false); setResent('') }

  const submit = async (e) => {
    e.preventDefault()
    const next = {}
    if (!/^\S+@\S+\.\S+$/.test(form.email)) next.email = 'Enter a valid email address.'
    if (!form.password) next.password = 'Enter your password.'
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return

    setLoading(true)
    try {
      await signIn(form)
      navigate(location.state?.from || '/', { replace: true })
    } catch (err) {
      setErrors(err.fieldErrors)
      setUnverified(err.code === 'email_not_verified')
      setFormError(Object.keys(err.fieldErrors).length || err.code === 'email_not_verified' ? '' : err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      title="Welcome back"
      subtitle="Sign in to continue to your dashboard."
      footer={<>New to MindPulse? <Link to="/signup">Create an account</Link></>}
    >
      <form onSubmit={submit} noValidate>
        {location.state?.notice && <Alert type="success">{location.state.notice}</Alert>}
        <Alert>{formError}</Alert>
        <Field label="Email" type="email" autoComplete="email" placeholder="you@example.com" value={form.email} onChange={set('email')} error={errors.email} />
        <Field label="Password" error={errors.password}>
          {(p) => <PasswordInput {...p} autoComplete="current-password" placeholder="Your password" value={form.password} onChange={set('password')} />}
        </Field>
        <div className="form-row">
          <label className="check">
            <input type="checkbox" checked={form.remember_me} onChange={set('remember_me')} />
            Remember me for 30 days
          </label>
          <Link to="/forgot-password" style={{ fontSize: 14, fontWeight: 600 }}>Forgot password?</Link>
        </div>
        <button className="btn btn-primary btn-block" disabled={loading}>
          {loading ? <LoaderCircle size={17} className="spin" /> : <LogIn size={17} />}
          {loading ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
      <Modal
        open={unverified}
        onClose={closeModal}
        icon={MailWarning}
        title="Verify your email to sign in"
        actions={
          <>
            <button type="button" className="btn btn-primary" onClick={resend} disabled={resending}>
              {resending && <LoaderCircle size={16} className="spin" />} Resend verification email
            </button>
            <button type="button" className="btn btn-ghost" onClick={closeModal}>OK, I'll check my inbox</button>
          </>
        }
      >
        <p>
          Your account <strong>{form.email}</strong> isn't verified yet. We emailed you a link. Open it, then sign in again.
          Check your spam folder too.
        </p>
        {resent && <p className="field-hint" style={{ marginTop: 10 }} role="status">{resent}</p>}
      </Modal>
    </AuthLayout>
  )
}
