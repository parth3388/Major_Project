import { passwordStrength } from '../../utils/emotions'

export default function PasswordStrength({ password }) {
  const { level, label } = passwordStrength(password)
  if (!password) return null
  return (
    <div className="strength" data-level={level} aria-live="polite">
      <div className="strength-bars" aria-hidden="true">
        <span /><span /><span /><span />
      </div>
      <small>Password strength: {label}</small>
    </div>
  )
}
