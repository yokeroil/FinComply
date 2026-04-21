import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, update, and_
from shared.database import get_db
from shared.models import ExceptionRecord, AgentPlan, AgentExecution, AgentEvaluation, WSPRecord, AuditEvent
from shared.schemas import (
    ExceptionListResponse, ExceptionSummary, ExceptionDetail,
    AgentPlanOut, AgentExecutionOut, AgentEvaluationOut,
    ApproveRequest, RejectRequest, EscalateRequest, OverrideRequest,
)
from auth.jwt import get_current_user, CurrentUser
from auth.rbac import require_permission
from shared.redis_client import get_redis

router = APIRouter()

VALID_TRANSITIONS = {
    "INGESTED":        {"PLANNING"},
    "PLANNING":        {"EXECUTING", "AGENT_FAILED"},
    "EXECUTING":       {"EVALUATING", "AGENT_FAILED"},
    "EVALUATING":      {"ANALYST_QUEUE", "SUPERVISOR_QUEUE", "REWORK", "AGENT_FAILED"},
    "REWORK":          {"PLANNING"},
    "ANALYST_QUEUE":   {"APPROVED", "REJECTED", "SUPERVISOR_QUEUE"},
    "SUPERVISOR_QUEUE":{"APPROVED", "REJECTED"},
    "APPROVED":        {"SUBMITTED", "CLOSED"},
    "SUBMITTED":       {"CONFIRMED", "RESUBMIT_FAILED", "CLOSED"},
    "CONFIRMED":       {"CLOSED"},
    "RESUBMIT_FAILED": {"SUPERVISOR_QUEUE"},
    "AGENT_FAILED":    {"ANALYST_QUEUE", "SUPERVISOR_QUEUE"},
    "REJECTED":        set(),
    "CLOSED":          set(),
}


def _to_summary(e: ExceptionRecord) -> ExceptionSummary:
    return ExceptionSummary(
        id=e.id, exception_class_id=e.exception_class_id, class_name=e.class_name,
        rule_citation=e.rule_citation, authorization_tier=e.authorization_tier,
        severity=e.severity, state=e.state, event_id=e.event_id, symbol=e.symbol,
        field_name=e.field_name, expected_value=e.expected_value, actual_value=e.actual_value,
        created_at=e.created_at, updated_at=e.updated_at,
    )


async def _compute_wsp_hash(record_data: dict, prev_hash: str) -> str:
    combined = json.dumps({**record_data, "hash_chain_prev": prev_hash}, sort_keys=True)
    return hashlib.sha256(combined.encode()).hexdigest()


async def _get_chain_head(r) -> str:
    head = await r.get("wsp:chain_head")
    return head or "0" * 64


async def _create_wsp(
    db: AsyncSession,
    exception: ExceptionRecord,
    reviewer: CurrentUser,
    disposition: str,
    override_notes: Optional[str] = None,
) -> WSPRecord:
    r = await get_redis()
    prev_hash = await _get_chain_head(r)

    agent_trace = json.dumps({"exception_id": str(exception.id), "loop_count": exception.loop_count})
    dse_trace = json.dumps({"class_id": exception.exception_class_id, "field": exception.field_name})

    record_data = {
        "exception_id": str(exception.id),
        "rule_cited": exception.rule_citation,
        "reviewer_id": reviewer.user_id,
        "reviewer_role": reviewer.role,
        "disposition": disposition,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    record_hash = await _compute_wsp_hash(record_data, prev_hash)

    wsp = WSPRecord(
        exception_id=exception.id,
        rule_cited=exception.rule_citation,
        reviewer_id=uuid.UUID(reviewer.user_id),
        reviewer_role=reviewer.role,
        disposition=disposition,
        agent_trace_hash=hashlib.sha256(agent_trace.encode()).hexdigest(),
        dse_trace_hash=hashlib.sha256(dse_trace.encode()).hexdigest(),
        hash_chain_prev=prev_hash,
        record_hash=record_hash,
        override_notes=override_notes,
        wsp_json=record_data,
    )
    db.add(wsp)
    await r.set("wsp:chain_head", record_hash)
    return wsp


@router.get("", response_model=ExceptionListResponse)
async def list_exceptions(
    state: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    class_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user: CurrentUser = require_permission("read_exceptions"),
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if state:
        filters.append(ExceptionRecord.state == state)
    if severity:
        filters.append(ExceptionRecord.severity == severity)
    if class_id:
        filters.append(ExceptionRecord.exception_class_id == class_id)

    count_q = select(func.count()).select_from(ExceptionRecord)
    if filters:
        count_q = count_q.where(and_(*filters))
    total = (await db.execute(count_q)).scalar()

    q = select(ExceptionRecord).order_by(ExceptionRecord.created_at.desc())
    if filters:
        q = q.where(and_(*filters))
    q = q.offset((page - 1) * page_size).limit(page_size)
    rows = (await db.execute(q)).scalars().all()

    return ExceptionListResponse(
        items=[_to_summary(e) for e in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{exception_id}", response_model=ExceptionDetail)
async def get_exception(
    exception_id: str,
    user: CurrentUser = require_permission("read_exceptions"),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id)))
    exc = result.scalar_one_or_none()
    if not exc:
        raise HTTPException(404, "Exception not found")

    plans = (await db.execute(
        select(AgentPlan).where(AgentPlan.exception_id == exc.id).order_by(AgentPlan.created_at)
    )).scalars().all()

    executions = (await db.execute(
        select(AgentExecution).where(AgentExecution.exception_id == exc.id).order_by(AgentExecution.created_at)
    )).scalars().all()

    evaluations = (await db.execute(
        select(AgentEvaluation).where(AgentEvaluation.exception_id == exc.id).order_by(AgentEvaluation.created_at)
    )).scalars().all()

    return ExceptionDetail(
        **_to_summary(exc).model_dump(),
        parent_order_id=exc.parent_order_id,
        raw_event=exc.raw_event or {},
        proposed_correction=exc.proposed_correction,
        override_notes=exc.override_notes,
        loop_count=exc.loop_count,
        rework_reason=exc.rework_reason,
        plans=[AgentPlanOut(
            id=p.id, loop_iteration=p.loop_iteration, model=p.model,
            plan_json=p.plan_json, input_tokens=p.input_tokens, output_tokens=p.output_tokens,
            cache_read_tokens=p.cache_read_tokens, latency_ms=p.latency_ms, created_at=p.created_at,
        ) for p in plans],
        executions=[AgentExecutionOut(
            id=x.id, loop_iteration=x.loop_iteration, model=x.model,
            tool_calls=x.tool_calls or [], evidence_bundle=x.evidence_bundle or {},
            input_tokens=x.input_tokens, output_tokens=x.output_tokens,
            latency_ms=x.latency_ms, created_at=x.created_at,
        ) for x in executions],
        evaluations=[AgentEvaluationOut(
            id=v.id, loop_iteration=v.loop_iteration, model=v.model,
            verdict=v.verdict, confidence_score=float(v.confidence_score) if v.confidence_score else None,
            rework_reason=v.rework_reason, evaluation_json=v.evaluation_json or {},
            latency_ms=v.latency_ms, created_at=v.created_at,
        ) for v in evaluations],
    )


async def _transition(db: AsyncSession, exc: ExceptionRecord, new_state: str) -> None:
    allowed = VALID_TRANSITIONS.get(exc.state, set())
    if new_state not in allowed:
        raise HTTPException(400, f"Cannot transition from {exc.state} to {new_state}")
    await db.execute(
        update(ExceptionRecord)
        .where(ExceptionRecord.id == exc.id)
        .values(state=new_state, updated_at=datetime.now(timezone.utc))
    )


@router.post("/{exception_id}/approve")
async def approve_exception(
    exception_id: str,
    req: ApproveRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id)))
    exc = result.scalar_one_or_none()
    if not exc:
        raise HTTPException(404, "Exception not found")

    from auth.rbac import ROLE_HIERARCHY
    perms = ROLE_HIERARCHY.get(user.role, set())
    if exc.state == "SUPERVISOR_QUEUE" and "approve_all" not in perms and "*" not in perms:
        raise HTTPException(403, "Supervisor queue requires approve_all permission")
    if exc.state == "ANALYST_QUEUE" and "approve_playbook" not in perms and "*" not in perms:
        raise HTTPException(403, "Analyst queue requires approve_playbook permission")

    await _transition(db, exc, "APPROVED")
    wsp = await _create_wsp(db, exc, user, "APPROVED", req.notes)
    db.add(AuditEvent(
        actor_id=uuid.UUID(user.user_id),
        action="APPROVE",
        resource="exception",
        resource_id=exception_id,
        detail={"notes": req.notes, "wsp_id": str(wsp.id)},
    ))
    await db.commit()
    return {"status": "approved", "wsp_id": str(wsp.id)}


@router.post("/{exception_id}/reject")
async def reject_exception(
    exception_id: str,
    req: RejectRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id)))
    exc = result.scalar_one_or_none()
    if not exc:
        raise HTTPException(404, "Exception not found")

    await _transition(db, exc, "REJECTED")
    wsp = await _create_wsp(db, exc, user, "REJECTED")
    db.add(AuditEvent(
        actor_id=uuid.UUID(user.user_id),
        action="REJECT",
        resource="exception",
        resource_id=exception_id,
        detail={"reason": req.reason},
    ))
    await db.commit()
    return {"status": "rejected", "wsp_id": str(wsp.id)}


@router.post("/{exception_id}/escalate")
async def escalate_exception(
    exception_id: str,
    req: EscalateRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = require_permission("escalate"),
):
    result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id)))
    exc = result.scalar_one_or_none()
    if not exc:
        raise HTTPException(404, "Exception not found")

    await _transition(db, exc, "SUPERVISOR_QUEUE")
    db.add(AuditEvent(
        actor_id=uuid.UUID(user.user_id),
        action="ESCALATE",
        resource="exception",
        resource_id=exception_id,
        detail={"notes": req.notes},
    ))
    await db.commit()
    return {"status": "escalated"}


@router.post("/{exception_id}/override")
async def override_exception(
    exception_id: str,
    req: OverrideRequest,
    db: AsyncSession = Depends(get_db),
    user: CurrentUser = require_permission("override"),
):
    result = await db.execute(select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id)))
    exc = result.scalar_one_or_none()
    if not exc:
        raise HTTPException(404, "Exception not found")

    await db.execute(
        update(ExceptionRecord)
        .where(ExceptionRecord.id == exc.id)
        .values(
            proposed_correction=req.correction,
            override_notes=req.justification,
            updated_at=datetime.now(timezone.utc),
        )
    )
    await _transition(db, exc, "APPROVED")
    wsp = await _create_wsp(db, exc, user, "OVERRIDE", req.justification)
    db.add(AuditEvent(
        actor_id=uuid.UUID(user.user_id),
        action="OVERRIDE",
        resource="exception",
        resource_id=exception_id,
        detail={"justification": req.justification},
    ))
    await db.commit()
    return {"status": "overridden", "wsp_id": str(wsp.id)}
