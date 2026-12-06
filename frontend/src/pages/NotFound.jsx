import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <div className="notfound">
      <div>
        <h1>404</h1>
        <p style={{ margin: '8px 0 20px', color: '#5b5e73' }}>We couldn't find that page.</p>
        <Link to="/" className="btn btn-primary">Back to dashboard</Link>
      </div>
    </div>
  )
}
