import { KeyRound, LoaderCircle } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { authApi } from '../../api/auth'
import AuthLayout from '../../components/layout/AuthLayout'
import Alert from '../../components/ui/Alert'
import Field from '../../components/ui/Field'
import PasswordInput from '../../components/ui/PasswordInput'
import PasswordStrength from '../../components/ui/PasswordStrength'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [errors, setErrors] = useState({})
  const [formError, setFormError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    const next = {}
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password))
      next.password = 'Use at least 8 characters with a letter and a number.'
    if (confirm !== password) next.confirm = 'Passwords do not match.'
    setErrors(next)
    setFormError('')
    if (Object.keys(next).length) return
    setLoading(true)
    try {
      await authApi.resetPassword(token, password)
      navigate('/signin', { replace: true, state: { notice: 'Password updated. Sign in with your new password.' } })
    } catch (err) {
      setErrors(err.fieldErrors)
      setFormError(Object.keys(err.fieldErrors).length ? '' : err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout title="Choose a new password" subtitle="Pick something strong you don't use elsewhere." footer={<Link to="/signin">Back to sign in</Link>}>
      {!token ? (
        <Alert>This reset link is missing its token. <Link to="/forgot-password">Request a new link</Link>.</Alert>
      ) : (
        <form onSubmit={submit} noValidate>
          <Alert>{formError}</Alert>
          <Field label="New password" error={errors.password}>
            {(p) => (
              <>
                <PasswordInput {...p} autoComplete="new-password" value={password} onChange={(e) => { setPassword(e.target.value); setErrors((er) => ({ ...er, password: undefined })) }} />
                <PasswordStrength password={password} />
              </>
            )}
          </Field>
          <Field label="Confirm new password" error={errors.confirm}>
            {(p) => <PasswordInput {...p} autoComplete="new-password" value={confirm} onChange={(e) => { setConfirm(e.target.value); setErrors((er) => ({ ...er, confirm: undefined })) }} />}
          </Field>
          <button className="btn btn-primary btn-block" disabled={loading}>
            {loading ? <LoaderCircle size={17} className="spin" /> : <KeyRound size={17} />}
            {loading ? 'Updating…' : 'Update password'}
          </button>
        </form>
      )}
    </AuthLayout>
  )
}
