import { Bell } from 'lucide-react'
import { useStats } from '../../api/hooks'

export default function TopBar() {
  const { data: stats } = useStats()
  const openCount = stats?.open_exceptions ?? 0

  return (
    <header className="h-14 border-b border-border-subtle flex items-center justify-between px-6 shrink-0">
      <div className="flex items-center gap-2">
        <div className="w-1.5 h-1.5 rounded-full bg-teal animate-pulse-slow" />
        <span className="text-xs text-signal-muted">System Operational</span>
      </div>
      <div className="flex items-center gap-4">
        <div className="relative">
          <Bell className="w-4 h-4 text-signal-muted" />
          {openCount > 0 && (
            <span className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full text-[10px] font-bold flex items-center justify-center"
              style={{ background: '#7C6BFF', color: 'white' }}>
              {openCount > 9 ? '9+' : openCount}
            </span>
          )}
        </div>
      </div>
    </header>
  )
}
