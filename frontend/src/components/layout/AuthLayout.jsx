import { CheckCircle2 } from 'lucide-react'
import Brand from '../ui/Brand'

export default function AuthLayout({ title, subtitle, children, footer }) {
  return (
    <div className="auth-shell">
      <aside className="auth-aside">
        <Brand />
        <div style={{ position: 'relative', zIndex: 1 }}>
          <h2>Understand expression and voice patterns, privately.</h2>
          <p>Analyze facial expressions and vocal signals with AI, and keep your history in one secure place.</p>
          <ul className="auth-points">
            <li><CheckCircle2 size={18} /> Face, voice and combined analysis</li>
            <li><CheckCircle2 size={18} /> Your history, saved to your account</li>
            <li><CheckCircle2 size={18} /> Passwords hashed, sessions protected</li>
          </ul>
        </div>
        <small style={{ opacity: 0.75, position: 'relative', zIndex: 1 }}>
          Estimates only. Not a clinical or diagnostic tool.
        </small>
      </aside>
      <main className="auth-main">
        <div className="auth-card">
          <div className="auth-mobile-brand"><Brand /></div>
          <h1>{title}</h1>
          <p className="auth-sub">{subtitle}</p>
          {children}
          {footer && <p className="auth-foot">{footer}</p>}
        </div>
      </main>
    </div>
  )
}
