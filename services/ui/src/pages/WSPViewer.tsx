import { useState } from 'react'
import { useWSPRecords, useChainVerify } from '../api/hooks'
import { fmtDateTime, fmtShortId } from '../utils/formatters'
import { Shield, ShieldAlert, ChevronDown, ChevronRight } from 'lucide-react'
import type { WSPRecord } from '../api/types'

function HashChainBadge() {
  const { data, isLoading } = useChainVerify()
  if (isLoading) return <span className="text-xs text-signal-faint">Verifying chain…</span>
  if (!data) return null
  return (
    <div className={`flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full border ${
      data.verified ? 'state-approved' : 'state-rejected'
    }`}>
      {data.verified
        ? <><Shield className="w-3.5 h-3.5" /> Chain Verified ({data.records_checked} records)</>
        : <><ShieldAlert className="w-3.5 h-3.5" /> {data.broken_links} integrity issue(s)</>
      }
    </div>
  )
}

function WSPRow({ record }: { record: WSPRecord }) {
  const [open, setOpen] = useState(false)
  return (
    <>
      <tr className="border-b border-border-subtle hover:bg-white/[0.02] cursor-pointer transition-colors"
        onClick={() => setOpen(!open)}>
        <td className="px-5 py-3">
          {open ? <ChevronDown className="w-3.5 h-3.5 text-signal-faint" /> : <ChevronRight className="w-3.5 h-3.5 text-signal-faint" />}
        </td>
        <td className="px-5 py-3 font-mono text-xs text-signal-faint">{fmtShortId(record.id)}</td>
        <td className="px-5 py-3 font-mono text-xs text-signal-faint">{fmtShortId(record.exception_id)}</td>
        <td className="px-5 py-3 text-sm text-signal-muted">{record.rule_cited}</td>
        <td className="px-5 py-3 text-xs text-signal-muted capitalize">{record.reviewer_role}</td>
        <td className="px-5 py-3">
          <span className={`text-xs px-2 py-1 rounded border font-medium ${
            record.disposition === 'APPROVED' ? 'state-approved' :
            record.disposition === 'REJECTED' ? 'state-rejected' : 'state-supervisor'
          }`}>{record.disposition}</span>
        </td>
        <td className="px-5 py-3 text-xs text-signal-faint">{fmtDateTime(record.review_timestamp)}</td>
      </tr>
      {open && (
        <tr className="border-b border-border-subtle">
          <td colSpan={7} className="px-5 py-4">
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <div className="text-signal-faint mb-1">Record Hash</div>
                <div className="font-mono text-signal-muted break-all">{record.record_hash}</div>
              </div>
              <div>
                <div className="text-signal-faint mb-1">Previous Hash</div>
                <div className="font-mono text-signal-muted break-all">{record.hash_chain_prev}</div>
              </div>
            </div>
            {record.override_notes && (
              <div className="mt-3 p-3 rounded text-xs" style={{ background: 'rgba(251,176,64,0.08)', border: '1px solid rgba(251,176,64,0.2)' }}>
                <div className="text-amber mb-1">Override Notes</div>
                <div className="text-signal-muted">{record.override_notes}</div>
              </div>
            )}
          </td>
        </tr>
      )}
    </>
  )
}

export default function WSPViewer() {
  const [page, setPage] = useState(1)
  const { data, isLoading } = useWSPRecords(page)

  return (
    <div className="space-y-5 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-signal-text">WSP Evidence</h1>
          <p className="text-sm text-signal-muted mt-0.5">Written supervisory procedures — hash-chained, append-only</p>
        </div>
        <HashChainBadge />
      </div>

      <div className="glass-card overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border-subtle">
              <th className="px-5 py-3 w-8" />
              {['WSP ID', 'Exception', 'Rule', 'Reviewer', 'Disposition', 'Date'].map(h => (
                <th key={h} className="text-left px-5 py-3 text-xs font-medium text-signal-faint uppercase tracking-wider">{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr><td colSpan={7} className="px-5 py-8 text-center text-signal-faint">Loading…</td></tr>
            ) : data?.items.length === 0 ? (
              <tr><td colSpan={7} className="px-5 py-8 text-center text-signal-faint">No WSP records yet</td></tr>
            ) : data?.items.map(r => <WSPRow key={r.id} record={r} />)}
          </tbody>
        </table>

        {data && data.total > 20 && (
          <div className="flex items-center justify-between px-5 py-3 border-t border-border-subtle">
            <span className="text-xs text-signal-faint">{data.total} total records</span>
            <div className="flex gap-2">
              <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} className="btn-ghost text-xs px-3 py-1 disabled:opacity-40">Prev</button>
              <button onClick={() => setPage(p => p + 1)} disabled={page * 20 >= data.total} className="btn-ghost text-xs px-3 py-1 disabled:opacity-40">Next</button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
