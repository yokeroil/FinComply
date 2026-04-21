export function fmtDate(iso: string): string {
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function fmtDateTime(iso: string): string {
  return new Date(iso).toLocaleString('en-US', {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}

export function fmtRate(rate: number): string {
  return (rate * 100).toFixed(3) + '%'
}

export function fmtShortId(id: string): string {
  return id.substring(0, 8).toUpperCase()
}

export function ageFromNow(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

export function severityColor(severity: string): string {
  switch (severity) {
    case 'CRITICAL': return '#FB7185'
    case 'HIGH':     return '#FBB040'
    case 'MEDIUM':   return '#7C6BFF'
    case 'LOW':      return '#A09AB8'
    default:         return '#A09AB8'
  }
}

export function stateLabel(state: string): string {
  const map: Record<string, string> = {
    INGESTED: 'Ingested',
    PLANNING: 'Planning',
    EXECUTING: 'Executing',
    EVALUATING: 'Evaluating',
    ANALYST_QUEUE: 'Analyst Queue',
    SUPERVISOR_QUEUE: 'Supervisor Queue',
    REWORK: 'Rework',
    AGENT_FAILED: 'Agent Failed',
    APPROVED: 'Approved',
    REJECTED: 'Rejected',
    SUBMITTED: 'Submitted',
    CONFIRMED: 'Confirmed',
    RESUBMIT_FAILED: 'Resubmit Failed',
    CLOSED: 'Closed',
  }
  return map[state] ?? state
}

export function stateClass(state: string): string {
  if (state === 'ANALYST_QUEUE') return 'state-analyst'
  if (state === 'SUPERVISOR_QUEUE') return 'state-supervisor'
  if (state === 'APPROVED' || state === 'CONFIRMED') return 'state-approved'
  if (state === 'REJECTED' || state === 'RESUBMIT_FAILED') return 'state-rejected'
  if (['PLANNING', 'EXECUTING', 'EVALUATING', 'REWORK'].includes(state)) return 'state-running'
  return 'state-closed'
}
