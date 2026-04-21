import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shield } from 'lucide-react'
import { useLogin } from '../api/hooks'
import { useAuthStore } from '../store/authStore'

const DEMO_USERS = [
  { username: 'analyst1', role: 'Analyst', desc: 'Analyst queue access' },
  { username: 'supervisor1', role: 'Supervisor', desc: 'Full approval + override' },
  { username: 'cco1', role: 'CCO', desc: 'Dashboard + read-only' },
  { username: 'admin', role: 'Admin', desc: 'All access' },
]

export default function Login() {
  const [username, setUsername] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()
  const setAuth = useAuthStore(s => s.setAuth)
  const login = useLogin()

  const handleLogin = async (u?: string) => {
    const user = u || username
    if (!user) { setError('Enter a username'); return }
    setError('')
    try {
      const data = await login.mutateAsync({ username: user, password: 'password' })
      setAuth({ token: data.access_token, userId: data.user_id, username: data.username, role: data.role, desk: data.desk })
      navigate('/app')
    } catch {
      setError('Login failed — is the API running? Check docker compose up.')
    }
  }

  return (
    <div className="min-h-screen bg-bg flex items-center justify-center p-6">
      {/* Orb */}
      <div className="fixed top-[-20%] left-[-10%] w-[600px] h-[600px] rounded-full opacity-20 animate-orb-float pointer-events-none"
        style={{ background: 'radial-gradient(circle, rgba(124,107,255,0.4) 0%, transparent 70%)' }} />

      <div className="w-full max-w-md relative z-10">
        <div className="flex items-center justify-center gap-2.5 mb-8">
          <div className="w-9 h-9 rounded-lg flex items-center justify-center"
            style={{ background: 'linear-gradient(135deg, #7C6BFF, #2DD4BF)' }}>
            <Shield className="w-5 h-5 text-white" />
          </div>
          <span className="text-xl font-semibold">FinComply</span>
        </div>

        <div className="glass-card p-8">
          <h1 className="text-xl font-semibold text-center mb-1">Sign In</h1>
          <p className="text-sm text-signal-muted text-center mb-6">Local dev — any username works</p>

          {/* Demo shortcuts */}
          <div className="grid grid-cols-2 gap-2 mb-6">
            {DEMO_USERS.map(u => (
              <button
                key={u.username}
                onClick={() => handleLogin(u.username)}
                className="p-3 rounded-lg text-left transition-all duration-200 border border-border-subtle hover:border-border-bright hover:bg-white/[0.04]"
              >
                <div className="text-sm font-medium text-signal-text">{u.username}</div>
                <div className="text-xs text-signal-faint mt-0.5">{u.role} · {u.desc}</div>
              </button>
            ))}
          </div>

          <div className="relative mb-4">
            <div className="absolute inset-0 flex items-center">
              <div className="w-full border-t border-border-subtle" />
            </div>
            <div className="relative flex justify-center text-xs text-signal-faint">
              <span className="bg-bg-2 px-2">or enter username</span>
            </div>
          </div>

          <input
            type="text"
            placeholder="username"
            value={username}
            onChange={e => setUsername(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && handleLogin()}
            className="w-full px-4 py-2.5 rounded-lg text-sm bg-white/[0.04] border border-border-subtle text-signal-text placeholder-signal-faint focus:outline-none focus:border-violet transition-colors"
          />

          {error && <p className="mt-2 text-xs text-rose">{error}</p>}

          <button
            onClick={() => handleLogin()}
            disabled={login.isPending}
            className="btn-primary w-full mt-4 text-sm py-2.5"
          >
            {login.isPending ? 'Signing in…' : 'Sign In'}
          </button>
        </div>
      </div>
    </div>
  )
}
