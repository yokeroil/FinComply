import { useQuery } from '@tanstack/react-query'
import client from '../api/client'
import { useAuthStore } from '../store/authStore'
import type { UserOut } from '../api/types'
import { fmtDate } from '../utils/formatters'

export default function Settings() {
  const role = useAuthStore(s => s.role)
  const { data: users, isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: () => client.get<UserOut[]>('/users').then(r => r.data),
    enabled: role === 'admin',
  })

  const ROLE_COLORS: Record<string, string> = {
    admin: '#FB7185', supervisor: '#FBB040', senior_analyst: '#7C6BFF',
    analyst: '#2DD4BF', cco: '#A09AB8', auditor: '#A09AB8', examiner: '#544F6E',
  }

  return (
    <div className="space-y-5 animate-fade-in">
      <div>
        <h1 className="text-xl font-semibold text-signal-text">Settings</h1>
        <p className="text-sm text-signal-muted mt-0.5">User management and configuration</p>
      </div>

      {role !== 'admin' ? (
        <div className="glass-card p-8 text-center">
          <p className="text-signal-faint text-sm">Admin access required to view user management.</p>
        </div>
      ) : (
        <div className="glass-card overflow-hidden">
          <div className="px-5 py-4 border-b border-border-subtle">
            <h2 className="font-medium text-signal-text text-sm">Users</h2>
          </div>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border-subtle">
                {['Username', 'Email', 'Role', 'Desk', 'Created'].map(h => (
                  <th key={h} className="text-left px-5 py-3 text-xs font-medium text-signal-faint uppercase tracking-wider">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading ? (
                <tr><td colSpan={5} className="px-5 py-8 text-center text-signal-faint">Loading…</td></tr>
              ) : users?.map(u => (
                <tr key={u.id} className="border-b border-border-subtle last:border-0">
                  <td className="px-5 py-3 text-signal-text font-medium">{u.username}</td>
                  <td className="px-5 py-3 text-signal-muted text-xs">{u.email}</td>
                  <td className="px-5 py-3">
                    <span className="text-xs px-2 py-1 rounded font-medium"
                      style={{ color: ROLE_COLORS[u.role] ?? '#A09AB8', background: `${ROLE_COLORS[u.role] ?? '#A09AB8'}18` }}>
                      {u.role}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-signal-muted text-sm">{u.desk ?? '—'}</td>
                  <td className="px-5 py-3 text-signal-faint text-xs">{fmtDate(u.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
