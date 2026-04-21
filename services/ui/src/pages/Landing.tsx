import { useNavigate } from 'react-router-dom'
import { Shield, Zap, GitBranch, BarChart3, Lock, CheckCircle } from 'lucide-react'
import { useAuthStore } from '../store/authStore'

export default function Landing() {
  const navigate = useNavigate()
  const token = useAuthStore(s => s.token)

  return (
    <div className="min-h-screen bg-bg overflow-hidden relative">
      {/* Background orbs */}
      <div className="fixed inset-0 pointer-events-none">
        <div className="absolute top-[-20%] left-[-10%] w-[700px] h-[700px] rounded-full opacity-30 animate-orb-float"
          style={{ background: 'radial-gradient(circle, rgba(124,107,255,0.4) 0%, transparent 70%)' }} />
        <div className="absolute bottom-[-20%] right-[-10%] w-[600px] h-[600px] rounded-full opacity-20 animate-orb-float-2"
          style={{ background: 'radial-gradient(circle, rgba(45,212,191,0.4) 0%, transparent 70%)' }} />
        <div className="absolute top-[40%] right-[20%] w-[400px] h-[400px] rounded-full opacity-15 animate-orb-float"
          style={{ background: 'radial-gradient(circle, rgba(124,107,255,0.3) 0%, transparent 70%)', animationDelay: '-4s' }} />
        {/* Grid */}
        <div className="absolute inset-0 opacity-[0.03]"
          style={{ backgroundImage: 'linear-gradient(rgba(255,255,255,0.5) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.5) 1px, transparent 1px)', backgroundSize: '40px 40px' }} />
      </div>

      {/* Nav */}
      <nav className="relative z-10 flex items-center justify-between px-8 py-5 border-b border-border-subtle">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg flex items-center justify-center"
            style={{ background: 'linear-gradient(135deg, #7C6BFF, #2DD4BF)' }}>
            <Shield className="w-4 h-4 text-white" />
          </div>
          <span className="font-semibold text-signal-text tracking-tight">FinComply</span>
        </div>
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium"
            style={{ background: 'rgba(45,212,191,0.1)', border: '1px solid rgba(45,212,191,0.3)', color: '#2DD4BF' }}>
            <span className="w-1.5 h-1.5 rounded-full bg-teal animate-pulse-slow" />
            System Operational
          </div>
          <button
            onClick={() => navigate(token ? '/app' : '/login')}
            className="btn-primary"
          >
            {token ? 'Go to Dashboard' : 'Launch Dashboard'}
          </button>
        </div>
      </nav>

      {/* Hero */}
      <main className="relative z-10 max-w-6xl mx-auto px-8 pt-24 pb-16">
        <div className="flex gap-16 items-start">
          {/* Left: copy */}
          <div className="flex-1 pt-4">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium mb-8"
              style={{ background: 'rgba(124,107,255,0.12)', border: '1px solid rgba(124,107,255,0.3)', color: '#BDB8FF' }}>
              <Zap className="w-3 h-3" />
              FINRA Rule 6800 Series · SEC Rule 611 · Reg SHO
            </div>

            <h1 className="text-5xl font-bold leading-tight mb-6 tracking-tight">
              AI-Powered{' '}
              <span style={{ background: 'linear-gradient(135deg, #7C6BFF, #2DD4BF)', WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent' }}>
                CAT Compliance
              </span>
              <br />for Investment Banks
            </h1>

            <p className="text-lg text-signal-muted leading-relaxed mb-10 max-w-xl">
              FinComply ingests FINRA feedback files, classifies all 20 CAT exception types deterministically,
              then runs a 3-model AI agent loop to investigate and draft corrections — all with a mandatory human gate.
            </p>

            <div className="flex gap-4">
              <button
                onClick={() => navigate(token ? '/app' : '/login')}
                className="btn-primary text-base px-7 py-3"
              >
                {token ? 'Open Dashboard' : 'Get Started'}
              </button>
              <a href="#features" className="btn-ghost text-base px-7 py-3 flex items-center gap-2">
                Learn More
              </a>
            </div>

            {/* Metrics strip */}
            <div className="flex gap-8 mt-12 pt-8 border-t border-border-subtle">
              {[
                { label: 'Target MTTR', value: '< 60s' },
                { label: 'Exception Classes', value: '20' },
                { label: 'Error Rate Target', value: '< 1%' },
                { label: 'Availability', value: '99.9%' },
              ].map(m => (
                <div key={m.label}>
                  <div className="text-xl font-bold text-signal-text">{m.value}</div>
                  <div className="text-xs text-signal-faint mt-0.5">{m.label}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Right: live dashboard card */}
          <div className="w-[380px] shrink-0 glass-card p-5">
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm font-medium text-signal-text">Live Exception Queue</span>
              <span className="text-xs px-2 py-0.5 rounded" style={{ background: 'rgba(45,212,191,0.1)', color: '#2DD4BF' }}>LIVE</span>
            </div>

            {/* Mini error rate */}
            <div className="flex items-center gap-3 p-3 rounded-lg mb-4"
              style={{ background: 'rgba(124,107,255,0.08)', border: '1px solid rgba(124,107,255,0.15)' }}>
              <div>
                <div className="text-xs text-signal-faint mb-0.5">Error Rate (Today)</div>
                <div className="text-2xl font-bold" style={{ color: '#7C6BFF' }}>0.97%</div>
              </div>
              <div className="ml-auto">
                <div className="w-16 h-16 relative">
                  <svg viewBox="0 0 36 36" className="w-16 h-16 -rotate-90">
                    <circle cx="18" cy="18" r="15.9" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="2.5" />
                    <circle cx="18" cy="18" r="15.9" fill="none" stroke="#7C6BFF" strokeWidth="2.5"
                      strokeDasharray={`${0.97 / 4.5 * 100} 100`} strokeLinecap="round" />
                  </svg>
                  <div className="absolute inset-0 flex items-center justify-center">
                    <span className="text-xs font-mono text-violet">✓</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Exception list */}
            {[
              { cls: 'EC-002', name: 'TIF Mismatch', sev: 'CRITICAL', state: 'SUPERVISOR_QUEUE' },
              { cls: 'EC-001', name: 'Late Report', sev: 'HIGH', state: 'ANALYST_QUEUE' },
              { cls: 'EC-013', name: 'Short Sale Locate', sev: 'CRITICAL', state: 'SUPERVISOR_QUEUE' },
              { cls: 'EC-005', name: 'Symbol Error', sev: 'MEDIUM', state: 'APPROVED' },
            ].map((exc) => (
              <div key={exc.cls} className="flex items-center gap-3 py-2.5 border-b border-border-subtle last:border-0">
                <span className="text-xs font-mono text-signal-faint w-14">{exc.cls}</span>
                <span className="text-sm text-signal-text flex-1">{exc.name}</span>
                <span className={`text-xs px-2 py-0.5 rounded border font-medium ${
                  exc.sev === 'CRITICAL' ? 'severity-critical' : exc.sev === 'HIGH' ? 'severity-high' : 'severity-medium'
                }`}>{exc.sev}</span>
              </div>
            ))}

            <div className="mt-4 text-center">
              <button onClick={() => navigate(token ? '/app' : '/login')} className="text-xs text-violet hover:text-violet-dim transition-colors">
                View all exceptions →
              </button>
            </div>
          </div>
        </div>

        {/* Features */}
        <div id="features" className="mt-24 grid grid-cols-3 gap-5">
          {[
            {
              icon: <Shield className="w-5 h-5" />,
              title: 'Deterministic Scoring Engine',
              desc: 'All 20 CAT exception classes classified by rule-based logic. LLM never writes regulated numeric values.',
              accent: '#7C6BFF',
            },
            {
              icon: <GitBranch className="w-5 h-5" />,
              title: '3-Model Agent Loop',
              desc: 'Planner (Opus) → Executor (Haiku) → Evaluator (Sonnet). Separate invocations, never self-evaluate.',
              accent: '#2DD4BF',
            },
            {
              icon: <Lock className="w-5 h-5" />,
              title: 'Mandatory Human Gate',
              desc: 'Playbook-eligible: analyst approval. Supervisor-required (EC-002,003,004,009,012,013,019): supervisor sign-off.',
              accent: '#FBB040',
            },
            {
              icon: <CheckCircle className="w-5 h-5" />,
              title: 'WSP Evidence Chain',
              desc: 'SHA-256 hash-chained append-only records. 7-year retention. Chain integrity verifiable on demand.',
              accent: '#7C6BFF',
            },
            {
              icon: <BarChart3 className="w-5 h-5" />,
              title: 'Live Error Rate Dashboard',
              desc: 'Rolling rate gauge, calendar heatmap, threshold alerts at 1% steady, 3% spike, 4.5% ceiling.',
              accent: '#2DD4BF',
            },
            {
              icon: <Zap className="w-5 h-5" />,
              title: 'RAG Rulebook',
              desc: 'FINRA/SEC corpus with hybrid retrieval. Manual approval gate for rule updates. AWC enforcement context.',
              accent: '#FBB040',
            },
          ].map(f => (
            <div key={f.title} className="glass-card p-5 animate-fade-in">
              <div className="w-9 h-9 rounded-lg flex items-center justify-center mb-4"
                style={{ background: `${f.accent}20`, color: f.accent, border: `1px solid ${f.accent}30` }}>
                {f.icon}
              </div>
              <h3 className="font-semibold text-signal-text mb-2">{f.title}</h3>
              <p className="text-sm text-signal-muted leading-relaxed">{f.desc}</p>
            </div>
          ))}
        </div>

        {/* Rule chips */}
        <div className="mt-16 text-center">
          <div className="text-xs text-signal-faint mb-4 uppercase tracking-widest">Regulatory Coverage</div>
          <div className="flex flex-wrap justify-center gap-2">
            {['FINRA Rule 6830', 'FINRA Rule 4590', 'FINRA Rule 6622', 'FINRA Rule 6470',
              'SEC Rule 611', 'SEC Rule 13h-1', 'Reg SHO Rule 203(b)', 'CAT NMS Plan'].map(r => (
              <span key={r} className="text-xs px-3 py-1.5 rounded-full font-medium"
                style={{ background: 'rgba(124,107,255,0.10)', color: '#BDB8FF', border: '1px solid rgba(124,107,255,0.25)' }}>
                {r}
              </span>
            ))}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-10 border-t border-border-subtle px-8 py-6 text-center">
        <p className="text-xs text-signal-faint">
          FinComply — Public CAT Compliance AI Agent · For educational and demonstration purposes
        </p>
      </footer>
    </div>
  )
}
