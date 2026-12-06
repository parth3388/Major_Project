import { Activity, ArrowUpRight, Brain, Camera, Clock, Layers, Mic, ScanFace, Smile } from 'lucide-react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { Link } from 'react-router-dom'
import { analysesApi } from '../api/analyses'
import AnalysisTable from '../components/analysis/AnalysisTable'
import Alert from '../components/ui/Alert'
import EmptyState from '../components/ui/EmptyState'
import PageHeader from '../components/ui/PageHeader'
import Skeleton from '../components/ui/Skeleton'
import { useAuth } from '../context/AuthContext'
import { useAsync } from '../hooks/useAsync'
import { emotionColor } from '../utils/emotions'

const MODULES = [
  { to: '/face-analysis', title: 'Face Analysis', text: 'Analyze facial expressions', icon: Camera, tone: 'purple' },
  { to: '/voice-analysis', title: 'Voice Analysis', text: 'Analyze vocal patterns', icon: Mic, tone: 'blue' },
  { to: '/multimodal-analysis', title: 'Multimodal Analysis', text: 'Combine face and voice signals', icon: Layers, tone: 'orange' },
]

function Stat({ icon: Icon, tone, label, value, foot, loading }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon tone-${tone}`}><Icon size={20} /></div>
      <p className="stat-label">{label}</p>
      {loading ? <Skeleton height={32} width="55%" style={{ margin: '6px 0' }} /> : <p className="stat-value">{value}</p>}
      <p className="stat-foot">{foot}</p>
    </div>
  )
}

export default function Dashboard() {
  const { user } = useAuth()
  const { data, error, loading, reload } = useAsync((signal) => analysesApi.stats(signal), [])
  const total = data?.total ?? 0

  return (
    <>
      <PageHeader title="Dashboard" subtitle="Your analysis activity at a glance" />

      <section className="welcome">
        <svg className="welcome-wave" viewBox="0 0 600 120" preserveAspectRatio="none" aria-hidden="true">
          <path d="M0 60 H170 l18 -42 l26 84 l22 -62 l14 20 H600" />
        </svg>
        <div className="welcome-text">
          <small>WELCOME BACK</small>
          <h1>Hi {user.full_name.split(' ')[0]}, good to see you</h1>
          <p>Read expression and voice patterns with your AI-powered dashboard.</p>
          <div className="welcome-actions">
            <Link to="/face-analysis" className="btn btn-light"><Camera size={16} /> Analyze face</Link>
            <Link to="/voice-analysis" className="btn btn-glass"><Mic size={16} /> Record voice</Link>
          </div>
        </div>
        <div className="welcome-logo" aria-hidden="true">
          <span className="ring r1" /><span className="ring r2" /><span className="ring r3" />
          <img src="/logo.png" alt="" width="104" height="104" />
        </div>
      </section>

      {error && (
        <Alert>
          {error} <button className="btn btn-sm btn-ghost" onClick={reload} style={{ marginLeft: 8 }}>Retry</button>
        </Alert>
      )}

      <section className="stats-grid">
        <Stat loading={loading} icon={Activity} tone="purple" label="Total analyses" value={total} foot="All time" />
        <Stat loading={loading} icon={Smile} tone="blue" label="Most detected" value={data?.top_emotion ?? '—'} foot={total ? 'Across your analyses' : 'Run an analysis to see this'} />
        <Stat loading={loading} icon={Clock} tone="orange" label="This month" value={data?.this_month ?? 0} foot="Analyses this month" />
        <Stat loading={loading} icon={ScanFace} tone="green" label="Multimodal" value={data?.by_kind?.multimodal ?? 0} foot="Face + voice sessions" />
      </section>

      <section className="content-grid">
        <div className="panel">
          <div className="panel-header">
            <div><h3>Expression distribution</h3><p>Predicted categories across your analyses</p></div>
          </div>
          {loading ? (
            <Skeleton height={210} />
          ) : !data?.distribution.length ? (
            <EmptyState icon={Brain} title="No data yet" text="Your distribution chart appears after your first analysis." />
          ) : (
            <div className="chart-area">
              <div className="donut">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.distribution} dataKey="count" nameKey="emotion" innerRadius={62} outerRadius={92} paddingAngle={3} stroke="none">
                      {data.distribution.map((d) => <Cell key={d.emotion} fill={emotionColor(d.emotion)} />)}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="donut-center"><strong>{total}</strong><span>analyses</span></div>
              </div>
              <div className="legend">
                {data.distribution.map((d) => (
                  <div className="legend-item" key={d.emotion}>
                    <span className="dot" style={{ background: emotionColor(d.emotion) }} />
                    <span>{d.emotion}</span>
                    <strong>{Math.round((d.count / total) * 100)}%</strong>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="panel">
          <div className="panel-header"><div><h3>Analysis modules</h3><p>Start a new analysis</p></div></div>
          {MODULES.map(({ to, title, text, icon: Icon, tone }) => (
            <Link to={to} className="module-card" key={to}>
              <div className={`stat-icon tone-${tone}`}><Icon size={20} /></div>
              <div className="module-info"><h4>{title}</h4><p>{text}</p></div>
              <ArrowUpRight size={18} color="#8a8da0" />
            </Link>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <div><h3>Recent analyses</h3><p>Your latest activity</p></div>
          <Link to="/history" className="btn btn-secondary btn-sm">View all <ArrowUpRight size={14} /></Link>
        </div>
        {loading ? (
          <Skeleton height={140} />
        ) : !data?.recent.length ? (
          <EmptyState icon={Activity} title="No analyses yet" text="Run a face, voice or multimodal analysis and it will show up here." action={<Link to="/face-analysis" className="btn btn-primary">Start your first analysis</Link>} />
        ) : (
          <AnalysisTable items={data.recent} />
        )}
      </section>
    </>
  )
}
