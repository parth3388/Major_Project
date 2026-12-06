import { Camera, History, Layers, LayoutDashboard, LogOut, Mic, Settings } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import Brand from '../ui/Brand'

const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/face-analysis', label: 'Face Analysis', icon: Camera },
  { to: '/voice-analysis', label: 'Voice Analysis', icon: Mic },
  { to: '/multimodal-analysis', label: 'Multimodal Analysis', icon: Layers },
  { to: '/history', label: 'History', icon: History },
]

const initials = (name) =>
  name.split(' ').filter(Boolean).slice(0, 2).map((p) => p[0].toUpperCase()).join('')

export default function AppLayout() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)

  useEffect(() => {
    if (!open) return
    const onKey = (e) => e.key === 'Escape' && setOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  const link = ({ isActive }) => `nav-link ${isActive ? 'active' : ''}`

  return (
    <div className="app-layout">
      <div className={`scrim ${open ? 'open' : ''}`} onClick={() => setOpen(false)} aria-hidden="true" />
      <aside className={`sidebar ${open ? 'open' : ''}`} aria-label="Primary">
        <Brand />
        <nav className="nav-section">
          <p className="nav-heading">MAIN MENU</p>
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className={link} onClick={() => setOpen(false)}>
              <Icon size={19} /> <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <nav className="nav-section">
          <p className="nav-heading">PREFERENCES</p>
          <NavLink to="/settings" className={link} onClick={() => setOpen(false)}>
            <Settings size={19} /> <span>Settings</span>
          </NavLink>
        </nav>
        <div className="sidebar-bottom">
          <div className="profile-card">
            <div className="avatar">{initials(user.full_name)}</div>
            <div className="profile-info">
              <h4>{user.full_name}</h4>
              <p>{user.email}</p>
            </div>
          </div>
          <button
            className="btn btn-ghost btn-block btn-sm"
            onClick={async () => {
              await signOut()
              navigate('/signin', { replace: true })
            }}
          >
            <LogOut size={16} /> Sign out
          </button>
        </div>
      </aside>
      <main className="main-content" id={open ? undefined : 'main'}>
        <Outlet context={{ openMenu: () => setOpen(true) }} />
      </main>
    </div>
  )
}
