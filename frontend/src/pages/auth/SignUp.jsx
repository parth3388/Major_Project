import { LoaderCircle, UserPlus } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthLayout from '../../components/layout/AuthLayout'
import Alert from '../../components/ui/Alert'
import Field from '../../components/ui/Field'
import PasswordInput from '../../components/ui/PasswordInput'
import PasswordStrength from '../../components/ui/PasswordStrength'
import { useAuth } from '../../context/AuthContext'
import CheckInbox from './CheckInbox'

function validate(f) {
  const e = {}
  if (f.full_name.trim().length < 2) e.full_name = 'Enter your full name.'
  if (!/^\S+@\S+\.\S+$/.test(f.email)) e.email = 'Enter a valid email address.'
  if (f.password.length < 8) e.password = 'Use at least 8 characters.'
  else if (!/[A-Za-z]/.test(f.password) || !/\d/.test(f.password)) e.password = 'Include at least one letter and one number.'
  if (f.confirm !== f.password) e.confirm = 'Passwords do not match.'
  if (!f.accept_terms) e.accept_terms = 'You must accept the terms to continue.'
  return e
}

export default function SignUp() {
  const { signUp } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', confirm: '', accept_terms: false })
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [loading, setLoading] = useState(false)
  const [sentTo, setSentTo] = useState('')

  const set = (key) => (e) => {
    setErrors((er) => ({ ...er, [key]: undefined }))
    setForm((f) => ({ ...f, [key]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }))
  }

  const submit = async (e) => {
    e.preventDefault()
    const next = validate(form)
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return

    setLoading(true)
    try {
      const { confirm: _confirm, ...payload } = form
      const res = await signUp(payload)
      if (res.verification_required) setSentTo(form.email)
      else navigate('/', { replace: true })
    } catch (err) {
      const fields = err.fieldErrors
      if (err.code === 'email_taken') setErrors({ email: err.message })
      else if (Object.keys(fields).length) setErrors(fields)
      else setFormError(err.message)
    } finally {
      setLoading(false)
    }
  }

  if (sentTo) return <CheckInbox email={sentTo} />

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Start analyzing and keep your history in one place."
      footer={<>Already have an account? <Link to="/signin">Sign in</Link></>}
    >
      <form onSubmit={submit} noValidate>
        <Alert>{formError}</Alert>
        <Field label="Full name" autoComplete="name" placeholder="Jane Doe" value={form.full_name} onChange={set('full_name')} error={errors.full_name} />
        <Field label="Email" type="email" autoComplete="email" placeholder="you@example.com" value={form.email} onChange={set('email')} error={errors.email} />
        <Field label="Password" error={errors.password} hint="At least 8 characters with a letter and a number.">
          {(p) => (
            <>
              <PasswordInput {...p} autoComplete="new-password" placeholder="Create a password" value={form.password} onChange={set('password')} />
              <PasswordStrength password={form.password} />
            </>
          )}
        </Field>
        <Field label="Confirm password" error={errors.confirm}>
          {(p) => <PasswordInput {...p} autoComplete="new-password" placeholder="Repeat your password" value={form.confirm} onChange={set('confirm')} />}
        </Field>
        <div className="field">
          <label className="check">
            <input type="checkbox" checked={form.accept_terms} onChange={set('accept_terms')} />
            <span>I agree to the Terms of Service and Privacy Policy.</span>
          </label>
          {errors.accept_terms && <span className="field-error">{errors.accept_terms}</span>}
        </div>
        <button className="btn btn-primary btn-block" disabled={loading}>
          {loading ? <LoaderCircle size={17} className="spin" /> : <UserPlus size={17} />}
          {loading ? 'Creating account…' : 'Create account'}
        </button>
      </form>
    </AuthLayout>
  )
}
