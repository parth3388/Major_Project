import { Eye, EyeOff } from 'lucide-react'
import { useState } from 'react'

export default function PasswordInput({ id, invalid, describedBy, ...props }) {
  const [shown, setShown] = useState(false)
  return (
    <div className="input-wrap">
      <input
        id={id}
        className="input has-icon"
        type={shown ? 'text' : 'password'}
        aria-invalid={invalid}
        aria-describedby={describedBy}
        {...props}
      />
      <button
        type="button"
        className="input-icon-btn"
        onClick={() => setShown((s) => !s)}
        aria-label={shown ? 'Hide password' : 'Show password'}
        aria-pressed={shown}
      >
        {shown ? <EyeOff size={18} /> : <Eye size={18} />}
      </button>
    </div>
  )
}
