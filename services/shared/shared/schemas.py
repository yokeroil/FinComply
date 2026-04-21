from datetime import datetime
from typing import Optional, Any
from uuid import UUID
from pydantic import BaseModel


# ─── Auth ────────────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str
    password: str = "password"


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    role: str
    desk: Optional[str] = None


# ─── Exceptions ──────────────────────────────────────────────────────────────

class ExceptionSummary(BaseModel):
    id: UUID
    exception_class_id: int
    class_name: str
    rule_citation: str
    authorization_tier: str
    severity: str
    state: str
    event_id: str
    symbol: Optional[str] = None
    field_name: Optional[str] = None
    expected_value: Optional[str] = None
    actual_value: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AgentPlanOut(BaseModel):
    id: UUID
    loop_iteration: int
    model: str
    plan_json: dict
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    cache_read_tokens: Optional[int] = None
    latency_ms: Optional[int] = None
    created_at: datetime


class AgentExecutionOut(BaseModel):
    id: UUID
    loop_iteration: int
    model: str
    tool_calls: list
    evidence_bundle: dict
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    latency_ms: Optional[int] = None
    created_at: datetime


class AgentEvaluationOut(BaseModel):
    id: UUID
    loop_iteration: int
    model: str
    verdict: str
    confidence_score: Optional[float] = None
    rework_reason: Optional[str] = None
    evaluation_json: dict
    latency_ms: Optional[int] = None
    created_at: datetime


class ExceptionDetail(ExceptionSummary):
    parent_order_id: Optional[str] = None
    raw_event: dict = {}
    proposed_correction: Optional[dict] = None
    override_notes: Optional[str] = None
    loop_count: int = 0
    rework_reason: Optional[str] = None
    plans: list[AgentPlanOut] = []
    executions: list[AgentExecutionOut] = []
    evaluations: list[AgentEvaluationOut] = []


class ExceptionListResponse(BaseModel):
    items: list[ExceptionSummary]
    total: int
    page: int
    page_size: int


class ApproveRequest(BaseModel):
    notes: Optional[str] = None


class RejectRequest(BaseModel):
    reason: str


class EscalateRequest(BaseModel):
    notes: Optional[str] = None


class OverrideRequest(BaseModel):
    correction: dict
    justification: str


# ─── Dashboard ───────────────────────────────────────────────────────────────

class ErrorRateResponse(BaseModel):
    current_rate: float
    rate_7d: float
    rate_30d: float
    threshold_steady: float = 0.01
    threshold_spike: float = 0.03
    threshold_alert: float = 0.045
    daily: list[dict] = []


class HeatmapResponse(BaseModel):
    month: str
    days: list[dict]


class StatsResponse(BaseModel):
    total_exceptions: int
    open_exceptions: int
    analyst_queue: int
    supervisor_queue: int
    approved_today: int
    avg_mttr_seconds: Optional[float] = None
    error_rate_today: float


# ─── WSP ─────────────────────────────────────────────────────────────────────

class WSPRecordOut(BaseModel):
    id: UUID
    exception_id: UUID
    rule_cited: str
    reviewer_role: str
    review_timestamp: datetime
    disposition: str
    hash_chain_prev: str
    record_hash: str
    corpus_version: str
    override_notes: Optional[str] = None
    wsp_json: dict


class WSPListResponse(BaseModel):
    items: list[WSPRecordOut]
    total: int


class ChainVerifyResponse(BaseModel):
    verified: bool
    records_checked: int
    broken_links: int
    detail: Optional[str] = None


# ─── Users ───────────────────────────────────────────────────────────────────

class UserOut(BaseModel):
    id: UUID
    username: str
    email: str
    role: str
    desk: Optional[str] = None
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    username: str
    email: str
    role: str
    desk: Optional[str] = None
