import { NavLink, useNavigate } from 'react-router-dom'
import { LayoutDashboard, FileText, Shield, Settings, LogOut } from 'lucide-react'
import { useAuthStore } from '../../store/authStore'
import clsx from 'clsx'

const NAV = [
  { to: '/app', icon: LayoutDashboard, label: 'Dashboard', end: true },
  { to: '/app/wsp', icon: FileText, label: 'WSP Evidence' },
  { to: '/app/settings', icon: Settings, label: 'Settings' },
]

export default function Sidebar() {
  const { username, role, logout } = useAuthStore()
  const navigate = useNavigate()

  return (
    <aside className="w-56 border-r border-border-subtle flex flex-col shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-2.5 px-5 py-4 border-b border-border-subtle">
        <div className="w-7 h-7 rounded-md flex items-center justify-center shrink-0"
          style={{ background: 'linear-gradient(135deg, #7C6BFF, #2DD4BF)' }}>
          <Shield className="w-3.5 h-3.5 text-white" />
        </div>
        <span className="font-semibold text-sm tracking-tight">FinComply</span>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 py-4 space-y-0.5">
        {NAV.map(({ to, icon: Icon, label, end }) => (
          <NavLink key={to} to={to} end={end}
            className={({ isActive }) => clsx(
              'flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-all duration-150',
              isActive
                ? 'bg-violet-subtle text-signal-text border border-violet/20'
                : 'text-signal-muted hover:text-signal-text hover:bg-white/[0.04]'
            )}>
            <Icon className="w-4 h-4 shrink-0" />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* User */}
      <div className="border-t border-border-subtle p-4">
        <div className="flex items-center justify-between">
          <div className="min-w-0">
            <div className="text-sm font-medium text-signal-text truncate">{username}</div>
            <div className="text-xs text-signal-faint capitalize">{role}</div>
          </div>
          <button
            onClick={() => { logout(); navigate('/login') }}
            className="p-1.5 rounded-md text-signal-faint hover:text-rose transition-colors">
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  )
}
