import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useExceptions, useStats, useErrorRate, useHeatmap } from '../api/hooks'
import { fmtRate, fmtShortId, ageFromNow, severityColor, stateLabel, stateClass } from '../utils/formatters'
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts'
import { AlertTriangle, TrendingUp, CheckCircle, Clock } from 'lucide-react'

function ErrorRateGauge({ rate }: { rate: number }) {
  const pct = Math.min(rate / 0.045 * 100, 100)
  const color = rate < 0.01 ? '#2DD4BF' : rate < 0.03 ? '#FBB040' : '#FB7185'
  const data = [
    { value: pct, color },
    { value: 100 - pct, color: 'transparent' },
  ]
  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between mb-3">
        <span className="text-sm font-medium text-signal-text">Error Rate (Today)</span>
        <TrendingUp className="w-4 h-4 text-signal-faint" />
      </div>
      <div className="relative h-32">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={data} cx="50%" cy="85%" startAngle={180} endAngle={0}
              innerRadius="60%" outerRadius="90%" dataKey="value" strokeWidth={0}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.color} opacity={i === 0 ? 1 : 0.08} />
              ))}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
        <div className="absolute inset-0 flex flex-col items-center justify-end pb-2">
          <div className="text-2xl font-bold" style={{ color }}>{fmtRate(rate)}</div>
          <div className="text-xs text-signal-faint">Target &lt; 1.0%</div>
        </div>
      </div>
      <div className="flex justify-between text-xs text-signal-faint mt-1">
        <span style={{ color: '#2DD4BF' }}>0%</span>
        <span style={{ color: '#FBB040' }}>3%</span>
        <span style={{ color: '#FB7185' }}>4.5%</span>
      </div>
    </div>
  )
}

function CalendarHeatmap() {
  const { data } = useHeatmap()
  if (!data) return null
  const maxRate = Math.max(...(data.days as { rate: number }[]).map((d: { rate: number }) => d.rate), 0.045)

  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between mb-4">
        <span className="text-sm font-medium text-signal-text">Monthly Error Rate</span>
        <span className="text-xs text-signal-faint">{data.month}</span>
      </div>
      <div className="grid grid-cols-7 gap-1">
        {['S','M','T','W','T','F','S'].map((d, i) => (
          <div key={i} className="text-center text-[10px] text-signal-faint pb-1">{d}</div>
        ))}
        {(data.days as { date: string; rate: number }[]).map((day) => {
          const pct = day.rate / maxRate
          const r = Math.round(251 * pct)
          const g = Math.round(113 + (212 - 113) * (1 - pct))
          const b = Math.round(133 + (191 - 133) * (1 - pct))
          const bg = day.rate === 0 ? 'rgba(255,255,255,0.04)' : `rgba(${r},${g},${b},${0.2 + pct * 0.6})`
          return (
            <div key={day.date} title={`${day.date}: ${fmtRate(day.rate)}`}
              className="aspect-square rounded-sm transition-opacity hover:opacity-80 cursor-default"
              style={{ background: bg, border: '1px solid rgba(255,255,255,0.06)' }} />
          )
        })}
      </div>
      <div className="flex items-center gap-2 mt-3 justify-end">
        <span className="text-[10px] text-signal-faint">Low</span>
        <div className="flex gap-0.5">
          {[0.04, 0.12, 0.25, 0.5, 0.8].map((o, i) => (
            <div key={i} className="w-3 h-3 rounded-sm" style={{ background: `rgba(45,212,191,${o})` }} />
          ))}
        </div>
        <span className="text-[10px] text-signal-faint">High</span>
      </div>
    </div>
  )
}

function StatsCards({ stats }: { stats: { total_exceptions: number; open_exceptions: number; analyst_queue: number; supervisor_queue: number; approved_today: number; error_rate_today: number } | undefined }) {
  if (!stats) return null
  const cards = [
    { label: 'Total Exceptions', value: stats.total_exceptions, icon: <AlertTriangle className="w-4 h-4" />, color: '#7C6BFF' },
    { label: 'Analyst Queue', value: stats.analyst_queue, icon: <Clock className="w-4 h-4" />, color: '#FBB040' },
    { label: 'Supervisor Queue', value: stats.supervisor_queue, icon: <AlertTriangle className="w-4 h-4" />, color: '#FB7185' },
    { label: 'Approved Today', value: stats.approved_today, icon: <CheckCircle className="w-4 h-4" />, color: '#2DD4BF' },
  ]
  return (
    <>
      {cards.map(c => (
        <div key={c.label} className="glass-card p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs text-signal-faint">{c.label}</span>
            <span style={{ color: c.color }}>{c.icon}</span>
          </div>
          <div className="text-2xl font-bold text-signal-text">{c.value}</div>
        </div>
      ))}
    </>
  )
}

const SEVERITY_FILTER = ['', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW']
const STATE_FILTER = ['', 'ANALYST_QUEUE', 'SUPERVISOR_QUEUE', 'APPROVED', 'REJECTED', 'AGENT_FAILED']

export default function Dashboard() {
  const navigate = useNavigate()
  const [severity, setSeverity] = useState('')
  const [state, setState] = useState('')
  const [page, setPage] = useState(1)

  const { data: stats } = useStats()
  const { data: errorRate } = useErrorRate()
  const { data: exceptions, isLoading } = useExceptions({ severity: severity || undefined, state: state || undefined, page })

  return (
    <div className="space-y-6 animate-fade-in">
      <div>
        <h1 className="text-xl font-semibold text-signal-text">Dashboard</h1>
        <p className="text-sm text-signal-muted mt-0.5">CAT exception monitoring & compliance overview</p>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-4 gap-4">
        <StatsCards stats={stats} />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-2 gap-4">
        <ErrorRateGauge rate={errorRate?.current_rate ?? 0} />
        <CalendarHeatmap />
      </div>

      {/* Exception queue */}
      <div className="glass-card">
        <div className="flex items-center justify-between p-5 border-b border-border-subtle">
          <h2 className="font-medium text-signal-text">Exception Queue</h2>
          <div className="flex items-center gap-3">
            <select value={severity} onChange={e => { setSeverity(e.target.value); setPage(1) }}
              className="text-xs bg-bg-2 border border-border-subtle rounded px-2 py-1.5 text-signal-muted focus:outline-none focus:border-violet">
              {SEVERITY_FILTER.map(s => <option key={s} value={s}>{s || 'All Severities'}</option>)}
            </select>
            <select value={state} onChange={e => { setState(e.target.value); setPage(1) }}
              className="text-xs bg-bg-2 border border-border-subtle rounded px-2 py-1.5 text-signal-muted focus:outline-none focus:border-violet">
              {STATE_FILTER.map(s => <option key={s} value={s}>{s ? stateLabel(s) : 'All States'}</option>)}
            </select>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border-subtle">
                {['ID', 'Class', 'Symbol', 'Severity', 'State', 'Age'].map(h => (
                  <th key={h} className="text-left px-5 py-3 text-xs font-medium text-signal-faint uppercase tracking-wider">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr><td colSpan={6} className="px-5 py-8 text-center text-signal-faint text-sm">Loading…</td></tr>
              ) : exceptions?.items.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-8 text-center text-signal-faint text-sm">No exceptions found</td></tr>
              ) : exceptions?.items.map(exc => (
                <tr key={exc.id}
                  onClick={() => navigate(`/app/exception/${exc.id}`)}
                  className="border-b border-border-subtle hover:bg-white/[0.02] cursor-pointer transition-colors">
                  <td className="px-5 py-3 font-mono text-xs text-signal-faint">{fmtShortId(exc.id)}</td>
                  <td className="px-5 py-3">
                    <div className="text-signal-text text-sm">{exc.class_name}</div>
                    <div className="text-xs text-signal-faint font-mono">EC-{String(exc.exception_class_id).padStart(3,'0')}</div>
                  </td>
                  <td className="px-5 py-3 font-mono text-sm text-signal-text">{exc.symbol ?? '—'}</td>
                  <td className="px-5 py-3">
                    <span className={`text-xs px-2 py-1 rounded border font-medium severity-${exc.severity.toLowerCase()}`}>
                      {exc.severity}
                    </span>
                  </td>
                  <td className="px-5 py-3">
                    <span className={`text-xs px-2 py-1 rounded border font-medium ${stateClass(exc.state)}`}>
                      {stateLabel(exc.state)}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-xs text-signal-faint">{ageFromNow(exc.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {exceptions && exceptions.total > exceptions.page_size && (
          <div className="flex items-center justify-between px-5 py-3 border-t border-border-subtle">
            <span className="text-xs text-signal-faint">{exceptions.total} total</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1}
                className="btn-ghost text-xs px-3 py-1 disabled:opacity-40">Prev</button>
              <button onClick={() => setPage(p => p + 1)}
                disabled={page * exceptions.page_size >= exceptions.total}
                className="btn-ghost text-xs px-3 py-1 disabled:opacity-40">Next</button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
