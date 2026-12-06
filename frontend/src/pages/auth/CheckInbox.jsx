import { LoaderCircle, MailCheck } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../../api/auth'
import AuthLayout from '../../components/layout/AuthLayout'
import Alert from '../../components/ui/Alert'

/** Shown after sign-up: the account can't be used until the emailed link is opened. */
export default function CheckInbox({ email }) {
  const [state, setState] = useState({ busy: false, msg: null })

  const resend = async () => {
    setState({ busy: true, msg: null })
    try {
      const res = await authApi.resendVerification(email)
      setState({ busy: false, msg: { type: 'success', text: res.message } })
    } catch (err) {
      setState({ busy: false, msg: { type: 'error', text: err.message } })
    }
  }

  return (
    <AuthLayout title="Check your email" subtitle={`We sent a verification link to ${email}.`} footer={<>Already verified? <Link to="/signin">Sign in</Link></>}>
      <div className="empty" style={{ padding: '8px 0 18px' }}>
        <div className="empty-icon"><MailCheck size={28} /></div>
        <p>Click the link in that email to activate your account. You can't sign in until you do. The link is valid for 48 hours.</p>
      </div>
      {state.msg && <Alert type={state.msg.type}>{state.msg.text}</Alert>}
      <button className="btn btn-ghost btn-block" onClick={resend} disabled={state.busy}>
        {state.busy && <LoaderCircle size={16} className="spin" />} Resend verification email
      </button>
    </AuthLayout>
  )
}
