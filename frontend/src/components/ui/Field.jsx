import { useId } from 'react'

/** Label + input + inline error. `children` replaces the default input (e.g. PasswordInput). */
export default function Field({ label, error, hint, children, ...inputProps }) {
  const id = useId()
  const describedBy = error ? `${id}-err` : hint ? `${id}-hint` : undefined
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children ? (
        children({ id, describedBy, invalid: !!error })
      ) : (
        <input id={id} className="input" aria-invalid={!!error} aria-describedby={describedBy} {...inputProps} />
      )}
      {error ? (
        <span id={`${id}-err`} className="field-error">{error}</span>
      ) : hint ? (
        <span id={`${id}-hint`} className="field-hint">{hint}</span>
      ) : null}
    </div>
  )
}
