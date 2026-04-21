import { useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { useException, useApprove, useReject, useEscalate, useOverride } from '../api/hooks'
import { useAuthStore } from '../store/authStore'
import { stateLabel, stateClass, fmtDateTime, severityColor } from '../utils/formatters'
import { ChevronDown, ChevronRight, ArrowLeft, CheckCircle, XCircle, ArrowUp, AlertTriangle } from 'lucide-react'
import type { AgentPlan, AgentExecution, AgentEvaluation } from '../api/types'

function AgentTracePanel({ plans, executions, evaluations }: {
  plans: AgentPlan[]; executions: AgentExecution[]; evaluations: AgentEvaluation[]
}) {
  const [open, setOpen] = useState<string | null>('plan')

  const Section = ({ id, title, children }: { id: string; title: string; children: React.ReactNode }) => (
    <div className="border-b border-border-subtle last:border-0">
      <button onClick={() => setOpen(open === id ? null : id)}
        className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/[0.02] transition-colors">
        <span className="text-sm font-medium text-signal-text">{title}</span>
        {open === id ? <ChevronDown className="w-4 h-4 text-signal-faint" /> : <ChevronRight className="w-4 h-4 text-signal-faint" />}
      </button>
      {open === id && <div className="px-4 pb-4">{children}</div>}
    </div>
  )

  return (
    <div className="glass-card">
      <div className="px-4 py-3 border-b border-border-subtle">
        <h3 className="text-sm font-medium text-signal-text">Agent Trace</h3>
      </div>

      <Section id="plan" title={`Planning (${plans.length} iteration${plans.length !== 1 ? 's' : ''})`}>
        {plans.length === 0 ? (
          <p className="text-xs text-signal-faint">No plan generated yet</p>
        ) : plans.map(p => (
          <div key={p.id} className="mb-3">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs text-signal-faint font-mono">{p.model}</span>
              {p.latency_ms && <span className="text-xs text-signal-faint">{p.latency_ms}ms</span>}
              {p.cache_read_tokens && <span className="text-xs px-1.5 py-0.5 rounded" style={{ background: 'rgba(45,212,191,0.1)', color: '#2DD4BF' }}>cache hit</span>}
            </div>
            <pre className="text-xs text-signal-muted bg-black/30 rounded p-3 overflow-auto max-h-48 font-mono leading-relaxed">
              {JSON.stringify(p.plan_json, null, 2)}
            </pre>
          </div>
        ))}
      </Section>

      <Section id="execute" title={`Execution (${executions.length} iteration${executions.length !== 1 ? 's' : ''})`}>
        {executions.length === 0 ? (
          <p className="text-xs text-signal-faint">No execution yet</p>
        ) : executions.map(x => (
          <div key={x.id} className="mb-3">
            <div className="text-xs text-signal-faint font-mono mb-2">{x.model} · {x.latency_ms}ms</div>
            <div className="space-y-2">
              {x.tool_calls.map((tc, i) => (
                <div key={i} className="rounded p-2.5 text-xs" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)' }}>
                  <div className="font-mono text-violet mb-1">{tc.tool}({JSON.stringify(tc.input).substring(0, 60)}…)</div>
                  <div className="text-signal-faint">{JSON.stringify(tc.output).substring(0, 120)}…</div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </Section>

      <Section id="evaluate" title={`Evaluation (${evaluations.length} iteration${evaluations.length !== 1 ? 's' : ''})`}>
        {evaluations.length === 0 ? (
          <p className="text-xs text-signal-faint">No evaluation yet</p>
        ) : evaluations.map(v => (
          <div key={v.id} className="mb-3">
            <div className="flex items-center gap-3 mb-2">
              <span className={`text-xs px-2 py-1 rounded border font-medium ${
                v.verdict === 'READY_FOR_HUMAN' ? 'state-approved' :
                v.verdict === 'NEEDS_REWORK' ? 'state-supervisor' : 'state-rejected'
              }`}>{v.verdict}</span>
              {v.confidence_score !== undefined && (
                <span className="text-xs text-signal-faint">
                  Confidence: <span className="text-signal-text">{(v.confidence_score * 100).toFixed(1)}%</span>
                </span>
              )}
            </div>
            {v.rework_reason && (
              <div className="text-xs text-amber p-2.5 rounded mb-2" style={{ background: 'rgba(251,176,64,0.08)', border: '1px solid rgba(251,176,64,0.2)' }}>
                {v.rework_reason}
              </div>
            )}
            <pre className="text-xs text-signal-muted bg-black/30 rounded p-3 overflow-auto max-h-40 font-mono leading-relaxed">
              {JSON.stringify(v.evaluation_json, null, 2)}
            </pre>
          </div>
        ))}
      </Section>
    </div>
  )
}

function ApprovalModal({ action, onConfirm, onCancel, needsJustification }: {
  action: string; onConfirm: (notes: string) => void; onCancel: () => void; needsJustification?: boolean
}) {
  const [notes, setNotes] = useState('')
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-6">
      <div className="absolute inset-0 bg-black/60 backdrop-blur-sm" onClick={onCancel} />
      <div className="relative glass-card-bright p-6 w-full max-w-md">
        <h3 className="font-semibold text-signal-text mb-1">{action}</h3>
        <p className="text-sm text-signal-muted mb-4">
          {needsJustification ? 'Provide justification for the override.' : 'Add notes (optional).'}
        </p>
        <textarea
          value={notes} onChange={e => setNotes(e.target.value)}
          placeholder={needsJustification ? 'Override justification (required)' : 'Notes (optional)'}
          rows={3}
          className="w-full px-3 py-2 rounded-lg text-sm bg-white/[0.04] border border-border-subtle text-signal-text placeholder-signal-faint focus:outline-none focus:border-violet resize-none"
        />
        <div className="flex gap-3 mt-4">
          <button onClick={onCancel} className="btn-ghost flex-1">Cancel</button>
          <button onClick={() => onConfirm(notes)} disabled={needsJustification && !notes.trim()}
            className="btn-primary flex-1 disabled:opacity-40">Confirm {action}</button>
        </div>
      </div>
    </div>
  )
}

export default function ExceptionDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const role = useAuthStore(s => s.role)
  const { data: exc, isLoading } = useException(id!)
  const approve = useApprove(id!)
  const reject = useReject(id!)
  const escalate = useEscalate(id!)
  const override = useOverride(id!)
  const [modal, setModal] = useState<'approve' | 'reject' | 'escalate' | 'override' | null>(null)

  if (isLoading) return <div className="text-center py-16 text-signal-faint">Loading…</div>
  if (!exc) return <div className="text-center py-16 text-signal-faint">Exception not found</div>

  const canApprove = exc.state === 'ANALYST_QUEUE' && ['analyst', 'senior_analyst', 'supervisor', 'admin'].includes(role ?? '')
    || exc.state === 'SUPERVISOR_QUEUE' && ['supervisor', 'admin'].includes(role ?? '')
  const canEscalate = exc.state === 'ANALYST_QUEUE' && ['analyst', 'senior_analyst', 'supervisor', 'admin'].includes(role ?? '')
  const canOverride = exc.state === 'SUPERVISOR_QUEUE' && ['supervisor', 'admin'].includes(role ?? '')

  const sevColor = severityColor(exc.severity)

  return (
    <div className="space-y-5 animate-fade-in">
      {/* Header */}
      <div className="flex items-start gap-4">
        <button onClick={() => navigate('/app')} className="mt-1 p-1.5 rounded-md text-signal-faint hover:text-signal-text transition-colors">
          <ArrowLeft className="w-4 h-4" />
        </button>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-3">
            <h1 className="text-xl font-semibold text-signal-text truncate">{exc.class_name}</h1>
            <span className={`text-xs px-2 py-1 rounded border font-medium ${stateClass(exc.state)}`}>
              {stateLabel(exc.state)}
            </span>
            <span className="text-xs px-2 py-1 rounded border font-medium"
              style={{ color: sevColor, background: `${sevColor}18`, borderColor: `${sevColor}40` }}>
              {exc.severity}
            </span>
          </div>
          <div className="flex items-center gap-4 mt-1">
            <span className="text-xs text-signal-faint font-mono">EC-{String(exc.exception_class_id).padStart(3,'0')}</span>
            <span className="text-xs text-signal-faint">{exc.rule_citation}</span>
            <span className="text-xs text-signal-faint">{exc.authorization_tier}</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-5">
        {/* Left: metadata + correction */}
        <div className="space-y-4">
          <div className="glass-card p-5">
            <h3 className="text-sm font-medium text-signal-text mb-4">Exception Details</h3>
            <div className="space-y-3">
              {[
                { label: 'Event ID', value: exc.event_id },
                { label: 'Symbol', value: exc.symbol },
                { label: 'Field', value: exc.field_name },
              ].map(row => row.value && (
                <div key={row.label}>
                  <div className="text-xs text-signal-faint mb-0.5">{row.label}</div>
                  <div className="text-sm font-mono text-signal-text">{row.value}</div>
                </div>
              ))}
              <div className="pt-2 border-t border-border-subtle">
                <div className="text-xs text-signal-faint mb-1.5">Correction</div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="p-2 rounded" style={{ background: 'rgba(251,113,133,0.08)', border: '1px solid rgba(251,113,133,0.2)' }}>
                    <div className="text-[10px] text-rose mb-0.5">Actual</div>
                    <div className="text-xs font-mono text-signal-text">{exc.actual_value ?? '—'}</div>
                  </div>
                  <div className="p-2 rounded" style={{ background: 'rgba(45,212,191,0.08)', border: '1px solid rgba(45,212,191,0.2)' }}>
                    <div className="text-[10px] text-teal mb-0.5">Expected</div>
                    <div className="text-xs font-mono text-signal-text">{exc.expected_value ?? '—'}</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Human Gate Actions */}
          {(canApprove || canEscalate || canOverride) && (
            <div className="glass-card p-5">
              <h3 className="text-sm font-medium text-signal-text mb-3">Actions</h3>
              <div className="space-y-2">
                {canApprove && (
                  <button onClick={() => setModal('approve')} className="btn-success w-full flex items-center justify-center gap-2">
                    <CheckCircle className="w-4 h-4" /> Approve
                  </button>
                )}
                {canEscalate && (
                  <button onClick={() => setModal('escalate')} className="btn-ghost w-full flex items-center justify-center gap-2">
                    <ArrowUp className="w-4 h-4" /> Escalate to Supervisor
                  </button>
                )}
                {canOverride && (
                  <button onClick={() => setModal('override')} className="btn-ghost w-full flex items-center justify-center gap-2">
                    <AlertTriangle className="w-4 h-4" /> Override
                  </button>
                )}
                {canApprove && (
                  <button onClick={() => setModal('reject')} className="btn-danger w-full flex items-center justify-center gap-2">
                    <XCircle className="w-4 h-4" /> Reject
                  </button>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Center + Right: Agent trace */}
        <div className="col-span-2">
          <AgentTracePanel
            plans={exc.plans}
            executions={exc.executions}
            evaluations={exc.evaluations}
          />

          {/* Raw event */}
          <div className="glass-card mt-5">
            <div className="px-4 py-3 border-b border-border-subtle">
              <h3 className="text-sm font-medium text-signal-text">Raw Event</h3>
            </div>
            <pre className="text-xs text-signal-muted p-4 overflow-auto max-h-48 font-mono leading-relaxed">
              {JSON.stringify(exc.raw_event, null, 2)}
            </pre>
          </div>
        </div>
      </div>

      {/* Modals */}
      {modal === 'approve' && (
        <ApprovalModal action="Approve Exception"
          onConfirm={async (notes) => { await approve.mutateAsync(notes); setModal(null) }}
          onCancel={() => setModal(null)} />
      )}
      {modal === 'reject' && (
        <ApprovalModal action="Reject Exception"
          onConfirm={async (reason) => { await reject.mutateAsync(reason || 'Rejected'); setModal(null) }}
          onCancel={() => setModal(null)} needsJustification />
      )}
      {modal === 'escalate' && (
        <ApprovalModal action="Escalate to Supervisor"
          onConfirm={async (notes) => { await escalate.mutateAsync(notes); setModal(null) }}
          onCancel={() => setModal(null)} />
      )}
      {modal === 'override' && (
        <ApprovalModal action="Override Exception"
          onConfirm={async (justification) => {
            await override.mutateAsync({ correction: exc.proposed_correction ?? {}, justification })
            setModal(null)
          }}
          onCancel={() => setModal(null)} needsJustification />
      )}
    </div>
  )
}
