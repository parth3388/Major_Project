import { useOutletContext } from 'react-router-dom'

export default function PageHeader({ title, subtitle, icon: Icon }) {
  const { openMenu } = useOutletContext() ?? {}
  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="menu-btn" onClick={openMenu} aria-label="Open navigation" type="button">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <path d="M4 7h16M4 12h16M4 17h16" />
          </svg>
        </button>
        <div className="page-title">
          <h1>{title}</h1>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </div>
      {Icon && <div className="page-icon"><Icon size={22} /></div>}
    </header>
  )
}
