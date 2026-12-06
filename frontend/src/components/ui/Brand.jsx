export default function Brand({ tagline = true }) {
  return (
    <div className="brand">
      <img className="brand-logo" src="/logo.png" alt="" width="42" height="42" />
      <div>
        <div className="brand-name">MindPulse<span> AI</span></div>
        {tagline && <small>Emotion Intelligence</small>}
      </div>
    </div>
  )
}
