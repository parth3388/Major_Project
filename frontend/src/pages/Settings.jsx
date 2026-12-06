import { KeyRound, LoaderCircle, LogOut, MailCheck, Save, Settings as SettingsIcon } from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { authApi } from '../api/auth'
import Alert from '../components/ui/Alert'
import Field from '../components/ui/Field'
import PageHeader from '../components/ui/PageHeader'
import PasswordInput from '../components/ui/PasswordInput'
import PasswordStrength from '../components/ui/PasswordStrength'
import { useAuth } from '../context/AuthContext'

function ProfileForm() {
  const { user, updateProfile } = useAuth()
  const [name, setName] = useState(user.full_name)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setMsg(null)
    if (name.trim().length < 2) return setMsg({ type: 'error', text: 'Enter your full name.' })
    setBusy(true)
    try {
      await updateProfile(name)
      setMsg({ type: 'success', text: 'Profile updated.' })
    } catch (err) {
      setMsg({ type: 'error', text: err.fieldErrors.full_name || err.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={submit} noValidate>
      <div className="panel-header"><div><h3>Profile</h3><p>Your name as shown in the app</p></div></div>
      {msg && <Alert type={msg.type}>{msg.text}</Alert>}
      <Field label="Full name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" />
      <Field label="Email" value={user.email} disabled hint="Email can't be changed." readOnly />
      <button className="btn btn-primary" disabled={busy || name.trim() === user.full_name}>
        {busy ? <LoaderCircle size={16} className="spin" /> : <Save size={16} />} Save changes
      </button>
    </form>
  )
}

function PasswordForm() {
  const [form, setForm] = useState({ current: '', next: '', confirm: '' })
  const [errors, setErrors] = useState({})
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const set = (k) => (e) => {
    setErrors((er) => ({ ...er, [k]: undefined }))
    setForm((f) => ({ ...f, [k]: e.target.value }))
  }

  const submit = async (e) => {
    e.preventDefault()
    setMsg(null)
    const next = {}
    if (!form.current) next.current = 'Enter your current password.'
    if (form.next.length < 8 || !/[A-Za-z]/.test(form.next) || !/\d/.test(form.next)) next.next = 'Use at least 8 characters with a letter and a number.'
    if (form.confirm !== form.next) next.confirm = 'Passwords do not match.'
    setErrors(next)
    if (Object.keys(next).length) return
    setBusy(true)
    try {
      await authApi.changePassword(form.current, form.next)
      setForm({ current: '', next: '', confirm: '' })
      setMsg({ type: 'success', text: 'Password changed. Other devices have been signed out.' })
    } catch (err) {
      if (err.code === 'wrong_password') setErrors({ current: err.message })
      else setMsg({ type: 'error', text: err.message })
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="panel" onSubmit={submit} noValidate>
      <div className="panel-header"><div><h3>Change password</h3><p>Other devices will be signed out</p></div></div>
      {msg && <Alert type={msg.type}>{msg.text}</Alert>}
      <Field label="Current password" error={errors.current}>
        {(p) => <PasswordInput {...p} autoComplete="current-password" value={form.current} onChange={set('current')} />}
      </Field>
      <Field label="New password" error={errors.next}>
        {(p) => (<><PasswordInput {...p} autoComplete="new-password" value={form.next} onChange={set('next')} /><PasswordStrength password={form.next} /></>)}
      </Field>
      <Field label="Confirm new password" error={errors.confirm}>
        {(p) => <PasswordInput {...p} autoComplete="new-password" value={form.confirm} onChange={set('confirm')} />}
      </Field>
      <button className="btn btn-primary" disabled={busy}>
        {busy ? <LoaderCircle size={16} className="spin" /> : <KeyRound size={16} />} Update password
      </button>
    </form>
  )
}

export default function Settings() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [msg, setMsg] = useState(null)

  const resend = async () => {
    try {
      await authApi.resendVerification(user.email)
      setMsg({ type: 'success', text: 'Verification email sent. Check your inbox.' })
    } catch (err) {
      setMsg({ type: 'error', text: err.message })
    }
  }

  return (
    <>
      <PageHeader title="Settings" subtitle="Manage your account" icon={SettingsIcon} />
      <div className="stack" style={{ maxWidth: 640 }}>
        <ProfileForm />
        <PasswordForm />
        <div className="panel">
          <div className="panel-header"><div><h3>Account</h3><p>Status and session</p></div></div>
          {msg && <Alert type={msg.type}>{msg.text}</Alert>}
          <div className="settings-list">
            <div className="settings-row">
              <span>Email status</span>
              {user.email_verified ? <span className="tag tag-happy">Verified</span> : (
                <span style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
                  <span className="tag tag-surprise">Not verified</span>
                  <button className="btn btn-secondary btn-sm" type="button" onClick={resend}><MailCheck size={15} /> Resend email</button>
                </span>
              )}
            </div>
            <div className="settings-row"><span>Member since</span><strong>{new Date(user.created_at).toLocaleDateString()}</strong></div>
          </div>
          <div style={{ marginTop: 20 }}>
            <button className="btn btn-danger" type="button" onClick={async () => { await signOut(); navigate('/signin', { replace: true }) }}>
              <LogOut size={16} /> Sign out
            </button>
          </div>
        </div>
      </div>
    </>
  )
}
