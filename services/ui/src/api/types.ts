export interface ExceptionSummary {
  id: string
  exception_class_id: number
  class_name: string
  rule_citation: string
  authorization_tier: 'PLAYBOOK_ELIGIBLE' | 'SUPERVISOR_REQUIRED'
  severity: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
  state: string
  event_id: string
  symbol?: string
  field_name?: string
  expected_value?: string
  actual_value?: string
  created_at: string
  updated_at: string
}

export interface AgentPlan {
  id: string
  loop_iteration: number
  model: string
  plan_json: Record<string, unknown>
  input_tokens?: number
  output_tokens?: number
  cache_read_tokens?: number
  latency_ms?: number
  created_at: string
}

export interface AgentExecution {
  id: string
  loop_iteration: number
  model: string
  tool_calls: ToolCall[]
  evidence_bundle: Record<string, unknown>
  input_tokens?: number
  output_tokens?: number
  latency_ms?: number
  created_at: string
}

export interface ToolCall {
  tool: string
  input: Record<string, unknown>
  output: Record<string, unknown>
  latency_ms: number
}

export interface AgentEvaluation {
  id: string
  loop_iteration: number
  model: string
  verdict: 'READY_FOR_HUMAN' | 'NEEDS_REWORK' | 'AGENT_FAILED'
  confidence_score?: number
  rework_reason?: string
  evaluation_json: Record<string, unknown>
  latency_ms?: number
  created_at: string
}

export interface ExceptionDetail extends ExceptionSummary {
  parent_order_id?: string
  raw_event: Record<string, unknown>
  proposed_correction?: Record<string, unknown>
  override_notes?: string
  loop_count: number
  rework_reason?: string
  plans: AgentPlan[]
  executions: AgentExecution[]
  evaluations: AgentEvaluation[]
}

export interface ExceptionListResponse {
  items: ExceptionSummary[]
  total: number
  page: number
  page_size: number
}

export interface ErrorRateResponse {
  current_rate: number
  rate_7d: number
  rate_30d: number
  threshold_steady: number
  threshold_spike: number
  threshold_alert: number
  daily: { date: string; rate: number; total: number; errors: number }[]
}

export interface HeatmapDay {
  date: string
  rate: number
}

export interface StatsResponse {
  total_exceptions: number
  open_exceptions: number
  analyst_queue: number
  supervisor_queue: number
  approved_today: number
  avg_mttr_seconds?: number
  error_rate_today: number
}

export interface WSPRecord {
  id: string
  exception_id: string
  rule_cited: string
  reviewer_role: string
  review_timestamp: string
  disposition: 'APPROVED' | 'REJECTED' | 'OVERRIDE'
  hash_chain_prev: string
  record_hash: string
  corpus_version: string
  override_notes?: string
  wsp_json: Record<string, unknown>
}

export interface WSPListResponse {
  items: WSPRecord[]
  total: number
}

export interface ChainVerifyResponse {
  verified: boolean
  records_checked: number
  broken_links: number
  detail?: string
}

export interface LoginResponse {
  access_token: string
  token_type: string
  user_id: string
  username: string
  role: string
  desk?: string
}

export interface UserOut {
  id: string
  username: string
  email: string
  role: string
  desk?: string
  is_active: boolean
  created_at: string
}
