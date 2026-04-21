# FinComply — Architecture Design & Implementation Plan

**Version:** 1.0  
**Date:** 2026-04-20  
**Status:** Approved for Development  
**Planned by:** Planner Agent (Claude Opus 4.5)  
**Document Owner:** Compliance Technology  

---

## Table of Contents

1. [Technology Stack](#1-technology-stack)
2. [System Architecture Overview](#2-system-architecture-overview)
3. [Component Architecture](#3-component-architecture)
4. [Data Modeling](#4-data-modeling)
5. [Performance Design](#5-performance-design)
6. [Scalability Design](#6-scalability-design)
7. [Security Design](#7-security-design)
8. [OCI Cloud Deployment](#8-oci-cloud-deployment)
9. [Local Deployment](#9-local-deployment)
10. [Live AI API Connections](#10-live-ai-api-connections)
11. [Complete User Flows](#11-complete-user-flows)
12. [Implementation Plan](#12-implementation-plan)
13. [Directory Structure](#13-directory-structure)

---

## 1. Technology Stack

### 1.1 Languages & Frameworks

| Layer | Technology | Justification |
|---|---|---|
| Backend services | **Python 3.12** | Anthropic SDK is Python-first; Databricks SQL connector is native Python; financial services ecosystem |
| Web framework | **FastAPI** | Async-native (critical for agent loop concurrency); auto OpenAPI spec; Pydantic validation |
| DSE engine | **Python + NumPy + Pandas** | Deterministic numeric computation; Pandas for feedback file batch processing; NumPy for error rate rolling windows |
| Frontend | **React 18 + TypeScript** | Type safety on complex WSP/exception schemas; strong ecosystem |
| Frontend build | **Vite** | Fast HMR; production-optimised bundling |
| Frontend state | **TanStack Query + Zustand** | Server state (exception queue polling, dashboard refresh); lightweight client state |
| Frontend charts | **Recharts + react-calendar-heatmap** | CCO dashboard: line charts, bar charts, gauge visualisations, calendar heatmap |
| PDF rendering | **WeasyPrint** | Python-native HTML-to-PDF; Jinja2 templates for WSP evidence; no external service dependency |
| Task scheduling | **APScheduler** | SFTP pull cron, memory consolidation, RAG crawl, T+1 batch clock check |

### 1.2 Databases & Storage

| Component | Technology | Justification |
|---|---|---|
| Primary relational DB | **PostgreSQL 16** | Exception metadata, workflow state, RBAC, playbook registry, audit log. ACID; supports pgvector for RAG |
| RAG vector store | **pgvector extension** | Co-located with PostgreSQL; no separate vector DB to operate; sufficient for ~10K rulebook documents |
| Trade data warehouse | **Databricks Delta Lake** | PRD mandate; Executor queries internal blotter, order events, options legs via Databricks SQL |
| Message queue | **Apache Kafka 3.7** | DSE intake, agent job queue, downstream event emission; backpressure, replay, spike-day throughput |
| Object storage | **OCI Object Storage** (prod) / **MinIO** (local) | Raw feedback files (90-day → 7-year), WSP PDFs, agent trace archives |
| Cache | **Redis 7** | Error rate counters, rolling windows, playbook cache, security master cache, WSP hash chain head |
| WSP evidence store | **PostgreSQL append-only table** | Hash chain enforced; `UPDATE`/`DELETE` blocked by database trigger; 7-year retention via partitioning |

### 1.3 AI / LLM

| Role | Model | Purpose |
|---|---|---|
| Planner | **Claude Opus 4.5** (`claude-opus-4-5`) | Complex reasoning; investigation plan generation; rule citation |
| Executor | **Claude Haiku 4.5** (`claude-haiku-4-5`) | Fast tool calling; evidence bundle assembly |
| Evaluator | **Claude Sonnet 4.5** (`claude-sonnet-4-5`) | Balanced reasoning; confidence scoring; cross-check against DSE |
| RAG Embeddings | **Voyage-3** (via Anthropic) | Rulebook document embedding |

All models accessed via the Anthropic Python SDK with a **provider abstraction layer** — swappable to Azure OpenAI, AWS Bedrock (Anthropic), or an on-prem model via the same interface without changing agent code.

### 1.4 Infrastructure

| Component | Technology |
|---|---|
| Orchestration (cloud) | OCI Container Engine for Kubernetes (OKE) |
| Orchestration (local) | Docker Compose |
| Service mesh (v2) | Istio (MVP: Kubernetes NetworkPolicy only) |
| CI/CD | GitHub Actions + OCI Container Registry |
| Secret management | OCI Vault (prod) / Docker `.env` + secrets (local) |
| Observability | OpenTelemetry + Prometheus + Grafana + Grafana Loki |
| Alerting | Grafana Alerting → PagerDuty webhook |

---

## 2. System Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                            FinComply Platform                                   │
│                                                                                 │
│  ┌──────────────────────────────────────────────────────────────────────────┐  │
│  │                         External Boundaries                              │  │
│  │  FINRA SFTP  │  Anthropic API  │  NIST Time API  │  Databricks SQL      │  │
│  └──────┬───────┴────────┬────────┴────────┬─────────┴────────┬────────────┘  │
│         │                │                 │                   │               │
│  ┌──────▼───────┐        │                 │                   │               │
│  │  Ingestion   │        │                 │                   │               │
│  │  Service     │        │                 │                   │               │
│  └──────┬───────┘        │                 │                   │               │
│         │ Kafka           │                 │                   │               │
│  ┌──────▼───────┐        │                 │                   │               │
│  │  DSE         │        │                 │                   │               │
│  │  (Classify)  │        │                 │                   │               │
│  └──────┬───────┘        │                 │                   │               │
│         │ Kafka           │                 │                   │               │
│  ┌──────▼───────────────────────────────┐  │                   │               │
│  │         Orchestrator                 │  │                   │               │
│  │  ┌──────────┐ ┌──────────┐ ┌──────┐ │  │                   │               │
│  │  │ Planner  │→│ Executor │→│Eval- │ │  │                   │               │
│  │  │ Opus 4.5 │ │ Haiku4.5 │ │uator │ │  │                   │               │
│  │  └──────────┘ └────┬─────┘ └──────┘ │  │                   │               │
│  │                    │ tools           │  │                   │               │
│  └────────────────────┼─────────────────┘  │                   │               │
│                        │                    │                   │               │
│  ┌─────────────────────▼──────────────────────────────────────▼─────────────┐ │
│  │  Tool Dispatch Layer                                                       │ │
│  │  SQL · RAG · MPID · FDID · Security Master · Clock Sync · Options · Route │ │
│  └─────────────────────────────────────────────────────────────────────────┘  │
│                                                                                 │
│  ┌────────────────────────┐    ┌─────────────────┐    ┌──────────────────────┐│
│  │   Human Gate           │    │  WSP Evidence   │    │  Audit Event Log     ││
│  │   Analyst/Supervisor   │    │  Vault (append) │    │  (append, 7-year)   ││
│  │   Approval Workflow    │    │  PDF + JSON     │    │  Hash chain         ││
│  └────────────┬───────────┘    └─────────────────┘    └──────────────────────┘│
│               │                                                                 │
│  ┌────────────▼───────────────────────────────────────────────────────────────┐│
│  │  Submission Channel Router (routes to firm's existing CAT/OTC pipeline)    ││
│  │  Never submits directly — labels + routes + human triggers final send      ││
│  └────────────────────────────────────────────────────────────────────────────┘│
│                                                                                 │
│  ┌────────────────────────────────────────────────────────────────────────────┐│
│  │  React SPA (Exception Queue | CCO Dashboard | WSP Pane | Audit Pane)       ││
│  └────────────────────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Component Architecture

FinComply is composed of **14 microservices**. All are stateless (state lives in PostgreSQL, Kafka, Redis, and Object Storage) so any service can be restarted or scaled without data loss.

### 3.1 Service Inventory

| Service | Port | Role | Scales With |
|---|---|---|---|
| `fincomply-api` | 8000 | API gateway, RBAC, routing | HTTP request load |
| `fincomply-ingestion` | — | SFTP pull, file parse, Kafka produce | Single instance (idempotent by file hash) |
| `fincomply-dse` | — | Schema validate, classify, error rate | Kafka consumer lag on `feedback.parsed` |
| `fincomply-orchestrator` | — | Agent loop coordination | Kafka consumer lag on `exceptions.agent-queue` |
| `fincomply-planner` | 8001 | Planner Agent (Opus 4.5) | Orchestrator demand |
| `fincomply-executor` | 8002 | Executor Agent (Haiku 4.5) + tools | Orchestrator demand |
| `fincomply-evaluator` | 8003 | Evaluator Agent (Sonnet 4.5) | Orchestrator demand |
| `fincomply-wsp` | 8004 | WSP evidence generation + PDF | Human gate event volume |
| `fincomply-rag` | 8005 | Rulebook RAG corpus + crawler | Query volume |
| `fincomply-memory` | 8006 | sessions.md + memory.md persistence | Low; single instance |
| `fincomply-clock` | 8007 | NIST clock-sync (real-time + T+1 batch) | Low; cron-driven |
| `fincomply-dashboard` | — | Pre-computed CCO dashboard metrics | Low; background worker |
| `fincomply-integration` | 8008 | Optional upstream/downstream connectors | Firm-configured |
| `fincomply-ui` | 3000 | React SPA (nginx) | Horizontal |

---

### 3.2 `fincomply-api` — API Gateway

**Responsibility:** Single HTTP entry point. JWT validation. RBAC enforcement. Request routing to downstream services.

**Framework:** FastAPI + `python-jose` (JWT) + `slowapi` (rate limiting)

**RBAC enforcement pattern:**

```python
# services/api/auth/rbac.py
from functools import wraps
from fastapi import HTTPException, Depends

ROLE_HIERARCHY = {
    "examiner":       {"read_audit"},
    "auditor":        {"read_audit", "read_wsp"},
    "analyst":        {"read_exceptions", "approve_playbook", "escalate"},
    "senior_analyst": {"read_exceptions", "approve_playbook", "escalate", "assign"},
    "supervisor":     {"read_exceptions", "approve_all", "override", "read_wsp", "sign_wsp"},
    "cco":            {"read_exceptions", "read_dashboard", "read_wsp", "read_audit", "certify_report"},
    "admin":          {"*"},
}

def require_permission(permission: str):
    def dependency(user = Depends(get_current_user)):
        role_perms = ROLE_HIERARCHY.get(user.role, set())
        if "*" not in role_perms and permission not in role_perms:
            raise HTTPException(403, detail=f"Permission '{permission}' required")
        return user
    return Depends(dependency)
```

**Key endpoints:**

| Method | Path | Permissions | Description |
|---|---|---|---|
| `GET` | `/api/v1/exceptions` | `read_exceptions` | List exceptions (filtered, paginated) |
| `GET` | `/api/v1/exceptions/{id}` | `read_exceptions` | Exception detail + agent trace |
| `POST` | `/api/v1/exceptions/{id}/approve` | `approve_playbook` or `approve_all` | Human gate approval |
| `POST` | `/api/v1/exceptions/{id}/reject` | `approve_playbook` or `approve_all` | Reject exception |
| `POST` | `/api/v1/exceptions/{id}/escalate` | `escalate` | Escalate to supervisor |
| `POST` | `/api/v1/exceptions/{id}/override` | `override` | Supervisor override with justification |
| `GET` | `/api/v1/dashboard/error-rate` | `read_dashboard` | Rolling error rate + daily breakdown |
| `GET` | `/api/v1/dashboard/heatmap` | `read_dashboard` | Calendar heatmap data |
| `GET` | `/api/v1/wsp/{id}` | `read_wsp` | WSP evidence record (JSON) |
| `GET` | `/api/v1/wsp/{id}/pdf` | `read_wsp` | WSP evidence PDF |
| `GET` | `/api/v1/wsp/chain-verify` | `read_audit` | Verify hash chain integrity |
| `GET` | `/api/v1/audit/trace/{exception_id}` | `read_audit` | Full audit trail |
| `POST` | `/api/v1/chat/rulebook` | any authenticated | Rulebook RAG query |
| `PUT` | `/api/v1/playbooks/{id}` | `admin` | Update playbook (versioned) |

---

### 3.3 `fincomply-ingestion` — Feedback File Pipeline

**Responsibility:** SFTP pull → integrity check → parse → produce to Kafka.

**Schedule:** Every 30 min during market hours (06:00–20:00 ET), every 60 min off-hours.

**Process:**

```python
# services/ingestion/worker.py

async def ingest_cycle():
    files = await sftp_client.list_new_files("/feedback")
    for file in files:
        file_hash = sha256(await sftp_client.download(file))
        
        # Idempotency: skip if already processed
        if await db.feedback_files.exists(file_hash=file_hash):
            continue
        
        # Store raw file (immutable)
        storage_path = await object_storage.put(
            bucket="fincomply-feedback",
            key=f"{date}/{file_hash}/{file.name}",
            content=file.content,
            retention_days=90,         # configurable to 7 years
        )
        
        # Parse FINRA feedback file format → internal event schema
        events = parse_finra_feedback(file.content)
        
        # Record in PostgreSQL
        feedback_file_id = await db.feedback_files.insert({
            "finra_filename": file.name,
            "finra_timestamp": events.metadata.timestamp,
            "file_hash_sha256": file_hash,
            "storage_path": storage_path,
            "event_count": len(events),
            "parse_status": "PARSED",
        })
        
        # Produce to Kafka in batches of 500
        for batch in chunks(events, 500):
            await kafka_producer.produce(
                topic="fincomply.feedback.parsed",
                messages=[{"feedback_file_id": feedback_file_id, **e} for e in batch],
            )
```

**Resilience:** On SFTP failure, exponential backoff (30s, 60s, 120s). Alert raised after 2-hour gap in expected file delivery. No data loss — files are processed on retry.

---

### 3.4 `fincomply-dse` — Deterministic Scoring Engine

**Responsibility:** Schema validation, 20-classifier exception detection, error rate computation. **Owns all numeric values.**

**Kafka consumer group:** `dse-consumers`  
**Input topic:** `fincomply.feedback.parsed`  
**Output topic:** `fincomply.exceptions.classified`

**Classifier registration pattern:**

```python
# services/dse/classifiers/registry.py
from dataclasses import dataclass
from typing import Callable

@dataclass
class ClassifierResult:
    exception_class_id: int
    rule_citation: str
    field: str
    expected: object
    actual: object
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    authorization_tier: str  # SUPERVISOR_REQUIRED | PLAYBOOK_ELIGIBLE

CLASSIFIERS: dict[int, Callable] = {}

def classifier(class_id: int):
    def decorator(fn: Callable):
        CLASSIFIERS[class_id] = fn
        return fn
    return decorator

# services/dse/classifiers/ec002_tif_mismatch.py
@classifier(class_id=2)
def classify_tif_mismatch(event: dict, context: ClassificationContext) -> ClassifierResult | None:
    submitted_tif = event.get("timeInForce")
    oms_tif = context.oms_snapshot.get("timeInForce")
    if submitted_tif and oms_tif and submitted_tif != oms_tif:
        return ClassifierResult(
            exception_class_id=2,
            rule_citation="FINRA Rule 6830",
            field="timeInForce",
            expected=oms_tif,         # DSE computes expected from OMS
            actual=submitted_tif,
            severity="CRITICAL",
            authorization_tier="SUPERVISOR_REQUIRED",
        )
    return None
```

**Error rate calculation:**

```python
# Atomic Redis counters — no race conditions
async def record_event(redis, date: str, is_error: bool):
    pipe = redis.pipeline()
    pipe.incr(f"total_count:{date}")
    if is_error:
        pipe.incr(f"error_count:{date}")
    counts = await pipe.execute()
    total, errors = counts[0], (await redis.get(f"error_count:{date}") or 0)
    rate = (int(errors) / int(total)) * 100
    if rate >= 4.5:
        await kafka_producer.produce("fincomply.alerts", {
            "type": "ERROR_RATE_THRESHOLD",
            "rate": rate,
            "threshold": 4.5,
            "date": date,
        })
```

---

### 3.5 `fincomply-orchestrator` — Agent Loop Coordinator

**Responsibility:** Manages the Planner → Executor → Evaluator loop per exception. Enforces timeout (3 min), max loops (3), and authorization routing.

```python
# services/orchestrator/loop.py

async def process_exception(exception_id: UUID):
    exception = await db.exceptions.get(exception_id)
    playbook = await playbook_registry.get(exception.exception_class_id)
    memory = await memory_service.get_current()

    for loop_iteration in range(3):
        await db.exceptions.update_state(exception_id, "PLANNING")

        # 1. Planner
        plan = await planner_client.plan(
            exception=exception,
            playbook=playbook,
            memory=memory,
            rework_reason=last_rework_reason,
        )

        await db.exceptions.update_state(exception_id, "EXECUTING")

        # 2. Executor
        evidence = await executor_client.execute(
            plan=plan,
            exception=exception,
        )

        await db.exceptions.update_state(exception_id, "EVALUATING")

        # 3. Evaluator
        evaluation = await evaluator_client.evaluate(
            plan=plan,
            evidence=evidence,
            exception=exception,
            dse_values=await dse_client.recompute(exception),
        )

        if evaluation.verdict == "READY_FOR_HUMAN":
            next_state = (
                "SUPERVISOR_QUEUE"
                if exception.authorization_tier == "SUPERVISOR_REQUIRED"
                else "ANALYST_QUEUE"
            )
            await db.exceptions.update_state(exception_id, next_state)
            await audit_log.record("AGENT_LOOP_COMPLETE", exception_id, evaluation)
            return

        # NEEDS_REWORK — continue loop
        last_rework_reason = evaluation.rework_reason
        await db.exceptions.increment_loop_count(exception_id)

    # Max loops exhausted
    await db.exceptions.update_state(exception_id, "AGENT_FAILED")
    await audit_log.record("AGENT_FAILED", exception_id, {"reason": "max_loops_exceeded"})
```

---

### 3.6 `fincomply-planner` — Planner Agent

**Responsibility:** Invokes Claude Opus 4.5. Produces a structured investigation plan.

**System prompt structure:**
```
[SYSTEM — cache_control: ephemeral]
You are the FinComply Planner Agent. Your role: produce an investigation plan for a CAT reporting exception.

CONSTRAINTS (never violate):
- Never propose numeric values for regulated fields. That is the DSE's responsibility.
- Every rule citation must match the exception class's playbook rule_citations list.
- Every tool call you recommend must be from the approved tool catalog.
- Plans must be deterministically re-executable.

PLAYBOOK: {playbook_json}
AGENT MEMORY: {memory_excerpt}

[USER]
EXCEPTION: {exception_object_json}
REWORK REASON (if applicable): {rework_reason}
```

**Tool available to Planner:** `query_rulebook_rag` — retrieves relevant rule text before producing plan.

**Output:** Structured JSON plan (validated by Pydantic model before returning to orchestrator).

---

### 3.7 `fincomply-executor` — Executor Agent

**Responsibility:** Invokes Claude Haiku 4.5. Executes the investigation plan via tool calls. Returns evidence bundle.

**Tool dispatch:**

```python
# services/executor/tools/registry.py

TOOL_REGISTRY = {
    "query_trade_warehouse":    TradeWarehouseTool(),
    "get_cat_feedback_file":    FeedbackFileTool(),
    "lookup_security_master":   SecurityMasterTool(),
    "lookup_mpid":              MPIDTool(),
    "lookup_fdid":              FDIDTool(),
    "lookup_lei":               LEITool(),
    "query_rulebook_rag":       RAGTool(),
    "get_nist_timestamp":       NISTClockTool(),
    "get_clock_sync_log":       ClockSyncLogTool(),
    "get_oms_dropcopy":         OMSDropcopyTool(),
    "get_ems_dropcopy":         EMSDropcopyTool(),
    "lookup_parent_order":      ParentOrderTool(),
    "get_inter_firm_route":     InterFirmRouteTool(),
    "get_options_leg_data":     OptionsLegTool(),
    "get_auction_imbalance":    AuctionImbalanceTool(),
    "get_clearing_recon_file":  ClearingReconTool(),
    "get_surveillance_alert":   SurveillanceTool(),  # optional
}

async def dispatch_tool(tool_name: str, params: dict) -> dict:
    tool = TOOL_REGISTRY.get(tool_name)
    if not tool:
        raise ToolNotFoundError(tool_name)

    start = time.monotonic()
    try:
        async with asyncio.timeout(tool.timeout_seconds):
            result = await tool.execute(params)
            latency_ms = int((time.monotonic() - start) * 1000)
            await audit_log.record_tool_call(tool_name, params, result, latency_ms, success=True)
            return result
    except (asyncio.TimeoutError, Exception) as e:
        latency_ms = int((time.monotonic() - start) * 1000)
        await audit_log.record_tool_call(tool_name, params, None, latency_ms, success=False, error=str(e))
        # Single retry
        await asyncio.sleep(2)
        return await tool.execute(params)  # raises on second failure
```

**Tool timeouts:**

| Tool | Timeout |
|---|---|
| `query_trade_warehouse` | 60s |
| `get_auction_imbalance` | 15s |
| `get_nist_timestamp` | 5s |
| All others | 30s |

---

### 3.8 `fincomply-evaluator` — Evaluator Agent

**Responsibility:** Invokes Claude Sonnet 4.5. Validates evidence bundle. Hard blocks any LLM-generated numeric field. Never evaluates the same exception it executed.

```python
# services/evaluator/evaluator.py

async def evaluate(plan, evidence, exception, dse_values) -> EvaluationResult:
    # Step 1: Numeric hard block (no LLM needed — pure Python)
    proposed_correction = evidence.proposed_correction
    for field, value in proposed_correction.items():
        if field in dse_values and value != dse_values[field]:
            return EvaluationResult(
                verdict="NEEDS_REWORK",
                confidence_score=0.0,
                numeric_block=True,
                rework_reason=f"Field '{field}': LLM proposed {value}, DSE requires {dse_values[field]}",
            )

    # Step 2: Schema validation (DSE rerun)
    schema_pass = await dse_client.validate_schema(proposed_correction)
    if not schema_pass:
        return EvaluationResult(verdict="NEEDS_REWORK", confidence_score=0.0, ...)

    # Step 3: LLM evaluation (Sonnet)
    llm_result = await llm_provider.complete(
        messages=[
            LLMMessage(role="system", content=EVALUATOR_SYSTEM_PROMPT),
            LLMMessage(role="user", content=build_evaluation_prompt(
                plan=plan,
                evidence=evidence,
                exception=exception,
                dse_values=dse_values,
            )),
        ],
        max_tokens=2048,
        temperature=0.0,
    )

    evaluation = parse_evaluation_response(llm_result.content)

    return EvaluationResult(
        verdict="READY_FOR_HUMAN" if evaluation.confidence >= 0.7 else "NEEDS_REWORK",
        confidence_score=evaluation.confidence,
        numeric_block=False,
        rule_citation_accurate=evaluation.rule_citation_accurate,
        schema_pass=schema_pass,
        evidence_sufficient=evaluation.evidence_sufficient,
        rework_reason=evaluation.rework_reason,
        awc_precedents_cited=evaluation.awc_precedents,
        evaluator_trace_hash=sha256(llm_result.content),
    )
```

---

### 3.9 `fincomply-wsp` — WSP Evidence System

**Responsibility:** Creates immutable WSP records with SHA-256 hash chain. Generates both JSON and PDF outputs.

```python
# services/wsp/wsp_service.py

async def create_wsp_record(
    exception_id: UUID,
    reviewer_id: str,
    reviewer_role: str,
    disposition: str,
    override_notes: str | None = None,
) -> WSPRecord:
    # Get chain head from Redis (avoids scanning full table)
    prev_hash = await redis.get("wsp:chain_head") or "0" * 64

    # Build record (excluding record_hash itself)
    record = {
        "exception_id": str(exception_id),
        "reviewer_id": reviewer_id,
        "reviewer_role": reviewer_role,
        "review_timestamp": datetime.utcnow().isoformat(),
        "disposition": disposition,
        "corpus_version": await rag_service.current_version(),
        "hash_chain_prev": prev_hash,
        "override_notes": override_notes,
        # ... all other fields ...
    }

    # Compute record hash (SHA-256 of canonical JSON)
    record_hash = sha256(json.dumps(record, sort_keys=True))
    record["record_hash"] = record_hash

    # Insert (append-only trigger blocks UPDATE/DELETE)
    wsp_id = await db.wsp_records.insert(record)

    # Update chain head
    await redis.set("wsp:chain_head", record_hash)

    # Generate PDF asynchronously
    asyncio.create_task(generate_and_store_pdf(wsp_id, record))

    return WSPRecord(**record, id=wsp_id)
```

**PDF template** (Jinja2 → WeasyPrint → OCI Object Storage):

```html
<!-- services/wsp/templates/wsp_evidence.html.j2 -->
<html>
<head><style>
  body { font-family: 'Georgia', serif; margin: 40px; }
  .header { border-bottom: 2px solid #1A3560; padding-bottom: 16px; }
  .field-row { display: flex; gap: 16px; margin-bottom: 8px; }
  .field-label { font-weight: bold; width: 200px; }
  .hash-chain { font-family: monospace; font-size: 10px; word-break: break-all; }
  .seal { border: 2px solid #1A3560; padding: 12px; margin-top: 24px; text-align: center; }
</style></head>
<body>
  <div class="header">
    <h1>FinComply — Written Supervisory Procedure Evidence Record</h1>
    <p>FINRA Rule 3110 | SEC Rule 17a-4 | Retained 7 years</p>
  </div>

  <div class="field-row"><span class="field-label">WSP Record ID:</span><span>{{ wsp_id }}</span></div>
  <div class="field-row"><span class="field-label">Exception ID:</span><span>{{ exception_id }}</span></div>
  <div class="field-row"><span class="field-label">Rule Cited:</span><span>{{ rule_cited }}</span></div>
  <div class="field-row"><span class="field-label">Reviewer:</span><span>{{ reviewer_id }} ({{ reviewer_role }})</span></div>
  <div class="field-row"><span class="field-label">Review Timestamp:</span><span>{{ review_timestamp }}</span></div>
  <div class="field-row"><span class="field-label">Disposition:</span><span>{{ disposition }}</span></div>
  <div class="field-row"><span class="field-label">Agent Trace Hash:</span><span class="hash-chain">{{ agent_trace_hash }}</span></div>
  <div class="field-row"><span class="field-label">DSE Trace Hash:</span><span class="hash-chain">{{ dse_trace_hash }}</span></div>
  <div class="field-row"><span class="field-label">Chain Prev Hash:</span><span class="hash-chain">{{ hash_chain_prev }}</span></div>
  <div class="field-row"><span class="field-label">Record Hash:</span><span class="hash-chain">{{ record_hash }}</span></div>
  <div class="field-row"><span class="field-label">Rulebook Corpus Version:</span><span>{{ corpus_version }}</span></div>

  {% if override_notes %}
  <div class="field-row"><span class="field-label">Override Notes:</span><span>{{ override_notes }}</span></div>
  {% endif %}

  <div class="seal">
    This record is cryptographically signed and forms part of a tamper-evident hash chain.
    Any modification to this record will break the chain and trigger an audit alert.
  </div>
</body>
</html>
```

---

### 3.10 `fincomply-rag` — Rulebook RAG Corpus

**Retrieval strategy:** Hybrid search — pgvector cosine similarity (top 20) + BM25 keyword match (top 20) → reciprocal rank fusion → top 5 chunks returned with source citation and corpus version.

**Crawler schedule:**
- FINRA.org, SEC.gov, FINRA Notices, AWC decisions: weekly (Sundays 02:00 ET)
- CAT NMS Plan, venue specs: monthly (first Sunday 02:00 ET)

**Change detection → approval gate:**

```python
# services/rag/crawler.py

async def crawl_and_propose():
    for source in SOURCES:
        new_content = await fetch(source.url)
        new_hash = sha256(new_content)
        existing = await db.rag_documents.get_latest(source.rule_id)

        if existing and existing.content_hash == new_hash:
            continue  # No change

        # Change detected — write proposal
        await db.rag_change_proposals.insert({
            "rule_id": source.rule_id,
            "source_url": source.url,
            "old_content_hash": existing.content_hash if existing else None,
            "new_content_hash": new_hash,
            "diff_summary": generate_diff_summary(existing.content if existing else "", new_content),
            "affected_classifiers": find_affected_classifiers(source.rule_id),
            "status": "PENDING",
        })
        # Notify Compliance Tech via email/dashboard notification
        await notify_compliance_tech(source.rule_id)
```

---

### 3.11 `fincomply-memory` — Agent Memory

**Responsibility:** Persists sessions.md and memory.md as versioned PostgreSQL rows. Agents read at loop start; write at session close.

```python
# services/memory/memory_service.py

async def get_current_memory() -> str:
    """Returns current memory.md content for agent consumption."""
    row = await db.memory_versions.get_latest("memory")
    return row.content if row else ""

async def write_session_summary(summary: str):
    """Appends a session summary to sessions.md (new version row)."""
    content = (await get_current_sessions()) + "\n\n" + summary
    await db.memory_versions.insert({
        "file_type": "sessions",
        "content": content,
        "version_hash": sha256(content),
    })

async def consolidate_memory():
    """Daily job: synthesizes sessions.md entries into memory.md."""
    sessions = await get_current_sessions()
    current_memory = await get_current_memory()

    # Use Haiku (cheap) to synthesize
    new_memory = await haiku_provider.complete(
        messages=[
            LLMMessage(role="system", content=MEMORY_CONSOLIDATION_PROMPT),
            LLMMessage(role="user", content=f"CURRENT MEMORY:\n{current_memory}\n\nNEW SESSIONS:\n{sessions}"),
        ]
    )

    await db.memory_versions.insert({
        "file_type": "memory",
        "content": new_memory.content,
        "version_hash": sha256(new_memory.content),
    })
```

---

## 4. Data Modeling

### 4.1 PostgreSQL Schema

```sql
-- ─── FEEDBACK FILES ───────────────────────────────────────────────────────────
CREATE TABLE feedback_files (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    finra_filename    VARCHAR(512) NOT NULL,
    finra_timestamp   TIMESTAMPTZ NOT NULL,
    receipt_timestamp TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    file_hash_sha256  CHAR(64) NOT NULL UNIQUE,
    storage_path      VARCHAR(1024) NOT NULL,
    event_count       INTEGER NOT NULL,
    parse_status      VARCHAR(20) NOT NULL CHECK (parse_status IN ('PENDING','PARSED','FAILED')),
    parse_error       TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─── EXCEPTIONS ───────────────────────────────────────────────────────────────
CREATE TABLE exceptions (
    id                          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id                    VARCHAR(128) NOT NULL,
    parent_order_id             VARCHAR(128),
    firm_designated_id          VARCHAR(128),
    exception_class_id          SMALLINT NOT NULL CHECK (exception_class_id BETWEEN 1 AND 20),
    rule_citation               VARCHAR(256) NOT NULL,
    field                       VARCHAR(128) NOT NULL,
    expected_value              JSONB,
    actual_value                JSONB,
    severity                    VARCHAR(10) NOT NULL CHECK (severity IN ('CRITICAL','HIGH','MEDIUM','LOW')),
    authorization_tier          VARCHAR(25) NOT NULL CHECK (authorization_tier IN ('SUPERVISOR_REQUIRED','PLAYBOOK_ELIGIBLE')),
    venue                       VARCHAR(20),
    trading_session             VARCHAR(15),
    state                       VARCHAR(25) NOT NULL DEFAULT 'INGESTED'
                                CHECK (state IN ('INGESTED','PLANNING','EXECUTING','EVALUATING',
                                                 'REWORK','AGENT_FAILED','ANALYST_QUEUE','SUPERVISOR_QUEUE',
                                                 'APPROVED','REJECTED','SUBMITTED','CONFIRMED',
                                                 'RESUBMIT_FAILED','CLOSED')),
    assigned_to                 VARCHAR(128),
    loop_count                  SMALLINT NOT NULL DEFAULT 0,
    feedback_file_id            UUID REFERENCES feedback_files(id),
    dse_trace_id                CHAR(64),
    submission_timestamp        TIMESTAMPTZ,
    rapid_remediation_deadline  TIMESTAMPTZ,
    correction_attempt_count    SMALLINT NOT NULL DEFAULT 0,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_exceptions_state    ON exceptions(state);
CREATE INDEX idx_exceptions_class    ON exceptions(exception_class_id);
CREATE INDEX idx_exceptions_severity ON exceptions(severity);
CREATE INDEX idx_exceptions_created  ON exceptions(created_at DESC);
CREATE INDEX idx_exceptions_event_id ON exceptions(event_id);
CREATE INDEX idx_exceptions_assigned ON exceptions(assigned_to) WHERE assigned_to IS NOT NULL;

-- ─── AGENT PLANS ──────────────────────────────────────────────────────────────
CREATE TABLE agent_plans (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exception_id        UUID NOT NULL REFERENCES exceptions(id),
    loop_iteration      SMALLINT NOT NULL,
    playbook_id         VARCHAR(64) NOT NULL,
    plan_json           JSONB NOT NULL,
    rule_citations      TEXT[] NOT NULL,
    estimated_confidence REAL,
    rework_reason       TEXT,
    llm_model           VARCHAR(64) NOT NULL,
    llm_input_tokens    INTEGER,
    llm_output_tokens   INTEGER,
    cache_read_tokens   INTEGER,
    latency_ms          INTEGER,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_plans_exception ON agent_plans(exception_id);

-- ─── AGENT EXECUTIONS ─────────────────────────────────────────────────────────
CREATE TABLE agent_executions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id             UUID NOT NULL REFERENCES agent_plans(id),
    exception_id        UUID NOT NULL REFERENCES exceptions(id),
    evidence_bundle     JSONB NOT NULL,
    tool_calls          JSONB NOT NULL,  -- [{tool, params, result, latency_ms, success}]
    tool_failure_count  SMALLINT NOT NULL DEFAULT 0,
    llm_model           VARCHAR(64) NOT NULL,
    llm_input_tokens    INTEGER,
    llm_output_tokens   INTEGER,
    latency_ms          INTEGER,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─── AGENT EVALUATIONS ────────────────────────────────────────────────────────
CREATE TABLE agent_evaluations (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    execution_id            UUID NOT NULL REFERENCES agent_executions(id),
    exception_id            UUID NOT NULL REFERENCES exceptions(id),
    verdict                 VARCHAR(20) NOT NULL CHECK (verdict IN ('READY_FOR_HUMAN','NEEDS_REWORK')),
    confidence_score        REAL NOT NULL,
    numeric_block           BOOLEAN NOT NULL DEFAULT FALSE,
    rule_citation_accurate  BOOLEAN NOT NULL,
    schema_pass             BOOLEAN NOT NULL,
    evidence_sufficient     BOOLEAN NOT NULL,
    rework_reason           TEXT,
    awc_precedents_cited    TEXT[],
    evaluator_trace_hash    CHAR(64),
    llm_model               VARCHAR(64) NOT NULL,
    llm_input_tokens        INTEGER,
    llm_output_tokens       INTEGER,
    latency_ms              INTEGER,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─── WSP RECORDS (APPEND-ONLY) ────────────────────────────────────────────────
CREATE TABLE wsp_records (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    exception_id            UUID NOT NULL REFERENCES exceptions(id),
    rule_cited              VARCHAR(256) NOT NULL,
    exception_class_id      SMALLINT NOT NULL,
    exception_class_name    VARCHAR(128) NOT NULL,
    reviewer_id             VARCHAR(128) NOT NULL,
    reviewer_role           VARCHAR(15) NOT NULL CHECK (reviewer_role IN ('ANALYST','SUPERVISOR')),
    review_timestamp        TIMESTAMPTZ NOT NULL,
    disposition             VARCHAR(10) NOT NULL CHECK (disposition IN ('APPROVED','REJECTED','OVERRIDE')),
    sample_definition       TEXT,
    agent_trace_hash        CHAR(64) NOT NULL,
    dse_trace_hash          CHAR(64) NOT NULL,
    evaluator_confidence    REAL,
    correction_payload_hash CHAR(64),
    submission_timestamp    TIMESTAMPTZ,
    submission_channel      VARCHAR(15) CHECK (submission_channel IN ('CAT','ORF','ADF','FIRM_SYSTEM')),
    submission_result       VARCHAR(10) CHECK (submission_result IN ('ACCEPTED','REJECTED','PENDING')),
    corpus_version          VARCHAR(32) NOT NULL,
    override_notes          TEXT,
    hash_chain_prev         CHAR(64),
    record_hash             CHAR(64) NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce append-only: block all UPDATE and DELETE
CREATE OR REPLACE FUNCTION deny_mutation()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Mutation of regulatory records is prohibited (SEC Rule 17a-4)';
END;
$$;

CREATE TRIGGER wsp_records_no_update
    BEFORE UPDATE OR DELETE ON wsp_records
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

CREATE INDEX idx_wsp_exception ON wsp_records(exception_id);
CREATE INDEX idx_wsp_created   ON wsp_records(created_at DESC);
CREATE INDEX idx_wsp_reviewer  ON wsp_records(reviewer_id);

-- ─── PLAYBOOKS ────────────────────────────────────────────────────────────────
CREATE TABLE playbooks (
    id                      VARCHAR(64) PRIMARY KEY,  -- e.g. 'PLAYBOOK-EC02-v1.0'
    exception_class_id      SMALLINT NOT NULL,
    exception_class_name    VARCHAR(128) NOT NULL,
    version                 VARCHAR(16) NOT NULL,
    authorization_tier      VARCHAR(25) NOT NULL,
    rule_citations          TEXT[] NOT NULL,
    investigation_steps     JSONB NOT NULL,
    correction_template     JSONB NOT NULL,
    wsp_evidence_template   JSONB NOT NULL,
    effective_from          DATE NOT NULL,
    corpus_version_required VARCHAR(32),
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(exception_class_id, version)
);

-- ─── RAG DOCUMENTS ────────────────────────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE rag_documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source          VARCHAR(64) NOT NULL,   -- 'FINRA','SEC','CAT_NMS','AWC','VENUE'
    source_url      VARCHAR(1024),
    rule_id         VARCHAR(64),
    title           VARCHAR(512) NOT NULL,
    content         TEXT NOT NULL,
    content_hash    CHAR(64) NOT NULL,
    corpus_version  VARCHAR(32) NOT NULL,
    embedding       vector(1536),
    chunk_index     INTEGER NOT NULL DEFAULT 0,
    parent_doc_id   UUID,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_rag_embedding ON rag_documents
    USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX idx_rag_source     ON rag_documents(source, is_active);

-- ─── RAG CHANGE PROPOSALS ─────────────────────────────────────────────────────
CREATE TABLE rag_change_proposals (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_id              VARCHAR(64) NOT NULL,
    source_url           VARCHAR(1024),
    old_content_hash     CHAR(64),
    new_content_hash     CHAR(64) NOT NULL,
    diff_summary         TEXT NOT NULL,
    affected_classifiers INTEGER[],
    status               VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                         CHECK (status IN ('PENDING','APPROVED','REJECTED','MODIFIED')),
    reviewed_by          VARCHAR(128),
    reviewed_at          TIMESTAMPTZ,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─── AUDIT EVENTS (APPEND-ONLY, PARTITIONED) ─────────────────────────────────
CREATE TABLE audit_events (
    id          UUID NOT NULL DEFAULT gen_random_uuid(),
    exception_id UUID,
    event_type  VARCHAR(64) NOT NULL,
    actor       VARCHAR(128),
    actor_role  VARCHAR(20),
    payload     JSONB NOT NULL,
    trace_id    VARCHAR(64),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (id, created_at)
) PARTITION BY RANGE (created_at);

-- Monthly partitions (script auto-creates 12 months ahead)
-- CREATE TABLE audit_events_2026_04 PARTITION OF audit_events
--     FOR VALUES FROM ('2026-04-01') TO ('2026-05-01');

CREATE TRIGGER audit_events_no_update
    BEFORE UPDATE OR DELETE ON audit_events
    FOR EACH ROW EXECUTE FUNCTION deny_mutation();

-- ─── USERS ────────────────────────────────────────────────────────────────────
CREATE TABLE users (
    id            VARCHAR(128) PRIMARY KEY,
    display_name  VARCHAR(256) NOT NULL,
    email         VARCHAR(256) NOT NULL UNIQUE,
    role          VARCHAR(20) NOT NULL CHECK (role IN
                  ('analyst','senior_analyst','supervisor','cco','auditor','examiner','admin')),
    business_unit VARCHAR(128),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    last_login    TIMESTAMPTZ,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ─── MEMORY VERSIONS ──────────────────────────────────────────────────────────
CREATE TABLE memory_versions (
    id            BIGSERIAL PRIMARY KEY,
    file_type     VARCHAR(20) NOT NULL CHECK (file_type IN ('sessions','memory')),
    content       TEXT NOT NULL,
    version_hash  CHAR(64) NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_memory_type ON memory_versions(file_type, created_at DESC);

-- ─── SUPPORTING TABLES ────────────────────────────────────────────────────────
CREATE TABLE error_rate_daily (
    trade_date      DATE PRIMARY KEY,
    total_submitted BIGINT NOT NULL,
    total_rejected  BIGINT NOT NULL,
    error_rate_pct  REAL NOT NULL,
    alert_triggered BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE clock_sync_logs (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    device_id        VARCHAR(128) NOT NULL,
    measured_ts      TIMESTAMPTZ NOT NULL,
    nist_reference   TIMESTAMPTZ NOT NULL,
    drift_ms         REAL NOT NULL,
    threshold_ms     REAL NOT NULL,
    pass             BOOLEAN NOT NULL,
    nist_resp_hash   CHAR(64),
    check_type       VARCHAR(10) NOT NULL CHECK (check_type IN ('REALTIME','BATCH')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_clock_device ON clock_sync_logs(device_id, created_at DESC);

CREATE TABLE security_master (
    symbol              VARCHAR(20) NOT NULL,
    cusip               CHAR(9),
    instrument_type     VARCHAR(20) NOT NULL,
    tick_size           NUMERIC(10,6),
    lot_size            INTEGER,
    round_lot_size      INTEGER,
    fractional_eligible BOOLEAN NOT NULL DEFAULT FALSE,
    price_band_low      NUMERIC(12,4),
    price_band_high     NUMERIC(12,4),
    effective_date      DATE NOT NULL,
    expiry_date         DATE,
    PRIMARY KEY (symbol, effective_date)
);
```

### 4.2 Kafka Topics

| Topic | Partitions | Replication | Retention | Key Strategy | Consumer Group |
|---|---|---|---|---|---|
| `fincomply.feedback.parsed` | 16 | 3 | 7 days | `feedback_file_id` | `dse-consumers` |
| `fincomply.exceptions.classified` | 16 | 3 | 7 days | `exception_id` | `orchestrator-consumers` |
| `fincomply.exceptions.agent-queue` | 32 | 3 | 7 days | `exception_class_id % 32` | `orchestrator-consumers` |
| `fincomply.corrections.approved` | 8 | 3 | 30 days | `exception_id` | `integration-consumers` |
| `fincomply.alerts` | 4 | 3 | 30 days | `alert_type` | `alert-consumers` |
| `fincomply.events.downstream` | 8 | 3 | 30 days | `exception_id` | firm-configured |

**Partition key rationale for `agent-queue`:** Key = `exception_class_id % 32`. Exceptions of the same class route to the same partition → same orchestrator consumer → better playbook cache locality in Redis.

### 4.3 Redis Key Patterns

| Key | Type | TTL | Purpose |
|---|---|---|---|
| `error_count:{YYYY-MM-DD}` | Counter | 90 days | Daily rejected event count |
| `total_count:{YYYY-MM-DD}` | Counter | 90 days | Daily total submitted count |
| `error_rate:7d` | String | 60s | 7-day rolling error rate |
| `error_rate:30d` | String | 60s | 30-day rolling error rate |
| `playbook:{class_id}:active` | String (JSON) | 1 hour | Active playbook for exception class |
| `secmaster:{symbol}:{date}` | String (JSON) | 24 hours | Security master entry |
| `nist:latest` | String | 1 second | NIST reference timestamp |
| `wsp:chain_head` | String | No expiry | Current WSP hash chain head |
| `dashboard:heatmap:{YYYY-MM}` | String (JSON) | 5 minutes | Pre-rendered heatmap month data |
| `auction:{venue}:{date}` | String (JSON) | 5 minutes | Venue auction imbalance data |
| `session:{jwt_jti}` | String | JWT TTL | JWT revocation list |

---

## 5. Performance Design

### 5.1 Latency Budget (< 60s p95)

| Stage | Budget | Mechanism |
|---|---|---|
| SFTP pull + file parse | 3s | Pre-scheduled pull; file already on disk when DSE starts |
| Kafka transit (parse → classify → agent queue) | 2s | In-memory Kafka; sub-ms per message |
| DSE classification (micro-batch) | 3s | Pure Python + NumPy; no LLM; Redis atomic counters |
| Planner Agent (Opus 4.5) | 10s | Prompt caching on system prompt + playbook; max_tokens=4096; temperature=0 |
| Executor Agent (Haiku 4.5) | 30s | Haiku fast inference; 3–5 tool calls; Databricks p95 < 5s/query; parallel tool dispatch where plan allows |
| Evaluator Agent (Sonnet 4.5) | 10s | Numeric hard block is instant Python; Sonnet on small context |
| State updates + routing | 2s | Single PostgreSQL write + Kafka produce |
| **Total** | **60s** | |

### 5.2 Spike Day Capacity

```
8M events/day → 93 events/second sustained
Peak burst (feedback file batch): 1,000 events/second for 15-min windows
At 6% error rate: 480,000 exceptions/day requiring agent processing
480,000 exceptions / 16 market hours = 30,000/hour = 8.3 exceptions/second
Each agent loop = ~50s wall clock
Concurrent agent loops needed = 8.3 × 50 = 415

With 32 Kafka partitions and 4 concurrent loops per orchestrator pod:
Required orchestrator pods = 415 / 4 ≈ 104 pods
```

HPA will auto-scale orchestrators from 4 → 128 pods based on Kafka consumer lag.

### 5.3 Prompt Caching Strategy

Anthropic prompt caching (5-minute TTL) is applied to the **system prompt + playbook** section:

```python
# Planner prompt structure — cache the expensive part
messages = [
    {
        "role": "system",
        "content": [
            {
                "type": "text",
                "text": PLANNER_SYSTEM_PROMPT + "\n\nPLAYBOOK:\n" + playbook_json,
                "cache_control": {"type": "ephemeral"},  # Cache breakpoint here
            }
        ]
    },
    {
        "role": "user",
        "content": exception_object_json  # Unique per exception — not cached
    }
]
```

For a class with 500 exceptions arriving in a 5-minute batch, only the **first** request pays full input token cost. All subsequent requests hit the cache. Estimated token cost reduction: **~85%** on Planner calls during high-volume periods.

### 5.4 Databricks Connection Pool

```python
# services/executor/tools/databricks_pool.py
from databricks import sql
import asyncio
from contextlib import asynccontextmanager

class DatabricksPool:
    def __init__(self, host, token, warehouse_id, pool_size=5):
        self._pool = asyncio.Queue(maxsize=pool_size)
        self._host = host
        self._token = token
        self._warehouse_id = warehouse_id

    async def initialize(self):
        for _ in range(self._pool.maxsize):
            conn = sql.connect(
                server_hostname=self._host,
                http_path=f"/sql/1.0/warehouses/{self._warehouse_id}",
                access_token=self._token,
            )
            await self._pool.put(conn)

    @asynccontextmanager
    async def acquire(self):
        conn = await asyncio.wait_for(self._pool.get(), timeout=10.0)
        try:
            yield conn
        except Exception:
            # On error, create a fresh connection instead of returning broken one
            conn = sql.connect(...)
            raise
        finally:
            await self._pool.put(conn)

    async def query(self, sql_text: str, params: dict = None) -> list[dict]:
        async with self.acquire() as conn:
            cursor = conn.cursor()
            cursor.execute(sql_text, params)
            return cursor.fetchall_as_dicts()
```

Circuit breaker: 5 consecutive Databricks failures → open circuit for 30s → Executor returns `TOOL_FAILED` for warehouse queries.

---

## 6. Scalability Design

### 6.1 Kubernetes HPA Configuration

```yaml
# k8s/hpa/orchestrator.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: fincomply-orchestrator
  namespace: fincomply
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: fincomply-orchestrator
  minReplicas: 4
  maxReplicas: 128
  metrics:
  - type: External
    external:
      metric:
        name: kafka_consumer_lag
        selector:
          matchLabels:
            topic: fincomply.exceptions.agent-queue
            consumer_group: orchestrator-consumers
      target:
        type: AverageValue
        averageValue: "100"
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 100            # Double pods per minute if needed
        periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 25
        periodSeconds: 120
---
# k8s/hpa/dse.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: fincomply-dse
  namespace: fincomply
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: fincomply-dse
  minReplicas: 2
  maxReplicas: 16
  metrics:
  - type: External
    external:
      metric:
        name: kafka_consumer_lag
        selector:
          matchLabels:
            topic: fincomply.feedback.parsed
            consumer_group: dse-consumers
      target:
        type: AverageValue
        averageValue: "5000"
```

### 6.2 OKE Node Pools

| Pool | Services | Shape | Min / Max Nodes |
|---|---|---|---|
| `system` | K8s system, monitoring, Grafana | VM.Standard.E4.Flex 4 OCPU / 32 GB | 2 / 3 |
| `services` | API, UI, ingestion, DSE, WSP, dashboard, clock, memory, RAG, integration | VM.Standard.E4.Flex 8 OCPU / 64 GB | 3 / 12 |
| `agents` | Planner, Executor, Evaluator, Orchestrator | VM.Standard.E4.Flex 4 OCPU / 32 GB | 4 / 40 |

Agent pods scale independently — they are the primary scaling vector on spike days.

### 6.3 Stateless Architecture Guarantee

Every application service is stateless. State lives in:
- **PostgreSQL** — persistent, replicated
- **Kafka** — persistent, replicated (RF=3)
- **Redis** — persistent (AOF), replicated
- **Object Storage** — durable, 3x replicated by OCI

This means: any pod can crash and restart without data loss or inconsistency. The orchestrator reads exception state from PostgreSQL on startup; in-progress loops are re-picked from Kafka (messages are committed only after state update).

---

## 7. Security Design

### 7.1 Network Topology (OCI VCN)

```
OCI VCN: 10.0.0.0/16
│
├── Public Subnet 10.0.0.0/24
│   ├── OCI Load Balancer (TLS 1.3 termination, WAF)
│   └── Security List: ALLOW 443 INBOUND; DENY all else
│
├── Private Subnet 10.0.1.0/24
│   ├── OKE Cluster (all 14 services)
│   ├── OCI PostgreSQL (private endpoint)
│   ├── OCI Streaming / Kafka (private endpoint)
│   └── OCI Cache / Redis (private endpoint)
│
└── Egress-Only Subnet 10.0.2.0/24
    ├── NAT Gateway → api.anthropic.com (HTTPS 443 only)
    ├── NAT Gateway → time.nist.gov (HTTPS 443)
    ├── NAT Gateway → sftp.finra.org (SFTP 22) — ingestion service only
    └── NAT Gateway → *.cloud.databricks.com (HTTPS 443) — executor only
    Security List: DENY ALL INBOUND; ALLOW specific OUTBOUND only
```

### 7.2 Zero Trust — Kubernetes NetworkPolicy

```yaml
# k8s/network-policy/executor-egress.yaml
# Executor can only reach: RAG, PostgreSQL, Redis, Databricks, NIST, Anthropic API
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: executor-egress
  namespace: fincomply
spec:
  podSelector:
    matchLabels:
      app: fincomply-executor
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: fincomply-rag
    ports:
    - port: 8005
  - to:
    - namespaceSelector:
        matchLabels:
          name: fincomply-infra
    ports:
    - port: 5432  # PostgreSQL
    - port: 6379  # Redis
  - to: []        # External (Databricks, NIST, Anthropic) — via NAT
    ports:
    - port: 443
```

### 7.3 Secret Management

All secrets stored in OCI Vault (FIPS 140-2 Level 3 HSM). Synced to Kubernetes secrets via OCI Vault CSI provider. Application reads from environment variables — never queries Vault directly.

| Secret | Rotation Policy |
|---|---|
| `ANTHROPIC_API_KEY` | 90-day automated rotation |
| `DATABRICKS_TOKEN` | 90-day |
| `FINRA_SFTP_PRIVATE_KEY` | Annual |
| `POSTGRES_PASSWORD` | 90-day |
| `REDIS_PASSWORD` | 90-day |
| `JWT_SIGNING_KEY` | 30-day with 7-day overlap |
| `KAFKA_SASL_PASSWORD` | 90-day |

Local dev: secrets in `.env` file. **`.env` is in `.gitignore`. Never committed.**

### 7.4 Authentication Flow

```
User → Browser → OCI Load Balancer (TLS 1.3)
  → fincomply-api: POST /api/v1/auth/saml/acs
  → Firm SAML IdP validates assertion
  → API issues JWT (RS256, 8h expiry, JTI in Redis for revocation)
  → Subsequent requests: Authorization: Bearer {jwt}
  → RBAC middleware validates role claim on every endpoint
```

**Local dev:** Mock SAML with configurable users in `config/dev-users.yaml`. No IdP required.

### 7.5 Prompt Injection Mitigation

1. **All agent prompts are structured JSON** — no free-form user text enters agent prompts
2. **RAG output sanitization** before inclusion in prompts (strip injection patterns)
3. **Rulebook chat** user input sanitised and scoped to RAG-only system prompt
4. **Output hard block** — Evaluator + DSE prevent hallucinated values from reaching submission channels regardless of injection

### 7.6 Audit Log Tamper Detection

1. WSP hash chain verified daily at 02:00 ET by `fincomply-wsp` chain-check job
2. `audit_events` and `wsp_records` tables protected by database trigger (deny mutation)
3. OCI Object Storage object lock on WSP PDFs (WORM policy, 7-year)
4. Chain break or anomalous delete attempt → CRITICAL alert to admin + CCO

---

## 8. OCI Cloud Deployment

### 8.1 OCI Service Map

| OCI Service | FinComply Use | Spec |
|---|---|---|
| **OKE** | All 14 services | 3-pool cluster; autoscale 4→40 agent pods |
| **OCI Streaming** | Kafka-compatible | 6 stream pools; 32 partitions on agent pool |
| **OCI PostgreSQL** | Primary DB | HA primary + standby; 2 OCPU / 32 GB / 2 TB |
| **OCI Cache (Redis)** | Cache + counters | 2-node; 16 GB |
| **OCI Object Storage** | Files, PDFs, archives | Standard tier; WORM on WSP bucket |
| **OCI Vault** | Secret management | FIPS 140-2 Level 3 HSM |
| **OCI Load Balancer** | Public HTTPS ingress | Layer 7; TLS 1.3; WAF |
| **OCI Container Registry** | Docker images | Private; image scanning |
| **OCI Monitoring + Logging** | Native metrics supplement | Alongside Prometheus/Grafana |
| **OCI Notifications** | Error rate SMS/email | 4.5% threshold alerts |
| **OCI VCN** | Network isolation | 3 subnets (public, private, egress-only) |

### 8.2 Helm Chart Structure

```
helm/fincomply/
├── Chart.yaml
├── values.yaml             # Defaults (local)
├── values-oci.yaml         # OCI overrides
├── values-prod.yaml        # Production overrides
└── templates/
    ├── api/                # Deployment, Service, HPA, NetworkPolicy
    ├── ingestion/
    ├── dse/
    ├── orchestrator/
    ├── planner/
    ├── executor/
    ├── evaluator/
    ├── wsp/
    ├── rag/
    ├── memory/
    ├── clock/
    ├── dashboard/
    ├── integration/
    ├── ui/
    ├── configmap.yaml      # Shared config
    └── secrets.yaml        # Secret references (OCI Vault CSI)
```

### 8.3 CI/CD Pipeline (GitHub Actions)

```yaml
# .github/workflows/deploy.yml
name: Deploy to OCI

on:
  push:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v4
    - run: pytest services/ --cov=services --cov-fail-under=80

  build-push:
    needs: test
    runs-on: ubuntu-latest
    strategy:
      matrix:
        service: [api, ingestion, dse, orchestrator, planner, executor,
                  evaluator, wsp, rag, memory, clock, dashboard, integration, ui]
    steps:
    - name: Build & push to OCI Registry
      run: |
        docker build -t ${{ vars.OCI_REGISTRY }}/fincomply-${{ matrix.service }}:${{ github.sha }} \
          -f services/${{ matrix.service }}/Dockerfile .
        docker push ${{ vars.OCI_REGISTRY }}/fincomply-${{ matrix.service }}:${{ github.sha }}

  deploy:
    needs: build-push
    runs-on: ubuntu-latest
    steps:
    - name: Helm upgrade
      run: |
        helm upgrade --install fincomply helm/fincomply \
          -f helm/fincomply/values-oci.yaml \
          --set global.imageTag=${{ github.sha }} \
          --namespace fincomply
```

---

## 9. Local Deployment

### 9.1 Docker Compose

```yaml
# docker-compose.yml
version: "3.9"

services:
  # ── Infrastructure ──────────────────────────────────────────────────────────
  postgres:
    image: pgvector/pgvector:pg16
    ports: ["5432:5432"]
    environment:
      POSTGRES_DB: fincomply
      POSTGRES_USER: fincomply
      POSTGRES_PASSWORD: localdev
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U fincomply"]
      interval: 5s
      timeout: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports: ["6379:6379"]
    command: redis-server --appendonly yes

  kafka:
    image: confluentinc/cp-kafka:7.6.0
    ports: ["9092:9092"]
    environment:
      KAFKA_NODE_ID: 1
      KAFKA_PROCESS_ROLES: broker,controller
      KAFKA_LISTENERS: PLAINTEXT://0.0.0.0:9092,CONTROLLER://0.0.0.0:9093
      KAFKA_ADVERTISED_LISTENERS: PLAINTEXT://kafka:9092
      KAFKA_CONTROLLER_QUORUM_VOTERS: 1@kafka:9093
      KAFKA_CONTROLLER_LISTENER_NAMES: CONTROLLER
      CLUSTER_ID: fincomply-local-dev
      KAFKA_OFFSETS_TOPIC_REPLICATION_FACTOR: 1
      KAFKA_LOG_RETENTION_HOURS: 168

  minio:
    image: minio/minio:latest
    ports: ["9000:9000", "9001:9001"]
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    volumes:
      - miniodata:/data

  # ── Mock External Services ───────────────────────────────────────────────────
  mock-sftp:
    image: atmoz/sftp:latest
    ports: ["2222:22"]
    command: finra:finra:::feedback
    volumes:
      - ./test-data/feedback-files:/home/finra/feedback

  mock-nist:
    build: ./mocks/nist
    ports: ["8090:8090"]
    # Returns current system time formatted as NIST API response

  mock-databricks:
    build: ./mocks/databricks
    ports: ["8091:8091"]
    # Returns fixture data for all SQL queries; use real Databricks by setting env vars

  # ── Application Services ─────────────────────────────────────────────────────
  fincomply-api:
    build: ./services/api
    ports: ["8000:8000"]
    env_file: .env
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
      KAFKA_BOOTSTRAP_SERVERS: kafka:9092
      JWT_SECRET: local-dev-secret-change-in-production
      CORS_ORIGINS: "http://localhost:3000"
      AUTH_MODE: mock                   # Use mock auth for local dev
    depends_on:
      postgres: { condition: service_healthy }
      redis:    { condition: service_started }
      kafka:    { condition: service_started }

  fincomply-ingestion:
    build: ./services/ingestion
    env_file: .env
    environment:
      SFTP_HOST: mock-sftp
      SFTP_PORT: 2222
      SFTP_USER: finra
      SFTP_PASSWORD: finra
      KAFKA_BOOTSTRAP_SERVERS: kafka:9092
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      OBJECT_STORAGE_ENDPOINT: http://minio:9000
      OBJECT_STORAGE_BUCKET: fincomply-feedback
      OBJECT_STORAGE_ACCESS_KEY: minioadmin
      OBJECT_STORAGE_SECRET_KEY: minioadmin
    depends_on: [postgres, kafka, minio, mock-sftp]

  fincomply-dse:
    build: ./services/dse
    environment:
      KAFKA_BOOTSTRAP_SERVERS: kafka:9092
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
    depends_on: [postgres, redis, kafka]

  fincomply-orchestrator:
    build: ./services/orchestrator
    environment:
      KAFKA_BOOTSTRAP_SERVERS: kafka:9092
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      PLANNER_URL: http://fincomply-planner:8001
      EXECUTOR_URL: http://fincomply-executor:8002
      EVALUATOR_URL: http://fincomply-evaluator:8003
      MEMORY_URL: http://fincomply-memory:8006
      AGENT_LOOP_TIMEOUT_SECONDS: 180
    depends_on: [postgres, kafka, fincomply-planner, fincomply-executor, fincomply-evaluator]

  fincomply-planner:
    build: ./services/planner
    ports: ["8001:8001"]
    env_file: .env                      # ANTHROPIC_API_KEY must be in .env
    environment:
      ANTHROPIC_MODEL: claude-opus-4-5-20251101
      RAG_URL: http://fincomply-rag:8005
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
    depends_on: [postgres, fincomply-rag]

  fincomply-executor:
    build: ./services/executor
    ports: ["8002:8002"]
    env_file: .env
    environment:
      ANTHROPIC_MODEL: claude-haiku-4-5-20251001
      RAG_URL: http://fincomply-rag:8005
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
      NIST_URL: http://mock-nist:8090
      DATABRICKS_URL: http://mock-databricks:8091  # Override with real credentials in .env
    depends_on: [postgres, redis, fincomply-rag, mock-nist, mock-databricks]

  fincomply-evaluator:
    build: ./services/evaluator
    ports: ["8003:8003"]
    env_file: .env
    environment:
      ANTHROPIC_MODEL: claude-sonnet-4-5-20251001
      RAG_URL: http://fincomply-rag:8005
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
    depends_on: [postgres, fincomply-rag]

  fincomply-wsp:
    build: ./services/wsp
    ports: ["8004:8004"]
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
      OBJECT_STORAGE_ENDPOINT: http://minio:9000
      OBJECT_STORAGE_BUCKET: fincomply-wsp
      OBJECT_STORAGE_ACCESS_KEY: minioadmin
      OBJECT_STORAGE_SECRET_KEY: minioadmin
    depends_on: [postgres, redis, minio]

  fincomply-rag:
    build: ./services/rag
    ports: ["8005:8005"]
    env_file: .env                      # ANTHROPIC_API_KEY for embeddings
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
    depends_on: [postgres]

  fincomply-memory:
    build: ./services/memory
    ports: ["8006:8006"]
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
    depends_on: [postgres]

  fincomply-clock:
    build: ./services/clock
    ports: ["8007:8007"]
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
      NIST_URL: http://mock-nist:8090
    depends_on: [postgres, redis, mock-nist]

  fincomply-dashboard:
    build: ./services/dashboard
    environment:
      DATABASE_URL: postgresql://fincomply:localdev@postgres:5432/fincomply
      REDIS_URL: redis://redis:6379
    depends_on: [postgres, redis]

  fincomply-ui:
    build: ./services/ui
    ports: ["3000:80"]
    environment:
      VITE_API_URL: http://localhost:8000
    depends_on: [fincomply-api]

volumes:
  pgdata:
  miniodata:
```

### 9.2 Quick Start (Local)

```bash
# 1. Copy environment template
cp .env.example .env

# 2. Add your Anthropic API key (the only required external credential)
echo "ANTHROPIC_API_KEY=sk-ant-api03-..." >> .env

# 3. Start all services
docker compose up -d

# 4. Run database migrations
docker compose exec fincomply-api alembic upgrade head

# 5. Seed playbooks + rulebook corpus (fixture data)
docker compose exec fincomply-rag python scripts/seed_corpus.py
docker compose exec fincomply-api python scripts/seed_playbooks.py

# 6. Drop test feedback files into mock SFTP
cp test-data/sample-feedback/*.dat test-data/feedback-files/

# 7. Open UI
open http://localhost:3000
# Default local users: admin/admin, analyst/analyst, supervisor/supervisor
```

### 9.3 OCI Service Substitutions (Local)

| OCI Service | Local Substitute | Notes |
|---|---|---|
| OCI Streaming | Confluent Kafka (KRaft, single broker) | RF=1 for local |
| OCI PostgreSQL | `pgvector/pgvector:pg16` Docker image | |
| OCI Cache | `redis:7-alpine` | |
| OCI Object Storage | MinIO | S3-compatible; same boto3 code works |
| OCI Vault | `.env` file + Docker secrets | `.env` is gitignored |
| OCI Load Balancer | Direct port mapping | |
| FINRA SFTP | `atmoz/sftp` with fixture files | |
| NIST API | Custom mock (returns system time) | |
| Databricks SQL | Custom mock (returns fixture data) | Or real credentials in `.env` |

---

## 10. Live AI API Connections

### 10.1 Provider Abstraction Layer

```python
# services/shared/llm/provider.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

@dataclass
class LLMMessage:
    role: str           # "system", "user", "assistant"
    content: str | list

@dataclass
class ToolDefinition:
    name: str
    description: str
    input_schema: dict

@dataclass
class LLMResponse:
    content: str
    tool_calls: list[dict] | None
    stop_reason: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int     # Anthropic prompt cache hits
    cache_creation_tokens: int

class LLMProvider(ABC):
    """Abstract interface — swap to any firm-approved LLM without changing agent code."""
    
    @abstractmethod
    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResponse: ...
    
    @abstractmethod
    def model_id(self) -> str: ...
    
    @abstractmethod
    def context_window(self) -> int: ...
```

### 10.2 Anthropic Implementation (with Tool Use + Prompt Caching)

```python
# services/shared/llm/claude_provider.py
import anthropic
import httpx

class ClaudeProvider(LLMProvider):
    def __init__(self, api_key: str, model: str, base_url: str | None = None):
        self._client = anthropic.AsyncAnthropic(
            api_key=api_key,
            base_url=base_url,      # Private endpoint for firm deployment
            max_retries=3,
            timeout=httpx.Timeout(120.0, connect=10.0),
        )
        self._model = model

    async def complete(
        self,
        messages: list[LLMMessage],
        tools: list[ToolDefinition] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResponse:
        # Extract system message and apply cache_control breakpoint
        system_msgs = [m for m in messages if m.role == "system"]
        user_msgs   = [m for m in messages if m.role != "system"]

        system_content = [
            {
                "type": "text",
                "text": m.content,
                "cache_control": {"type": "ephemeral"},  # Prompt caching
            }
            for m in system_msgs
        ] if system_msgs else []

        # Tool loop — handle tool_use → tool_result cycles
        history = [{"role": m.role, "content": m.content} for m in user_msgs]
        tool_defs = [
            {"name": t.name, "description": t.description, "input_schema": t.input_schema}
            for t in (tools or [])
        ]

        while True:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_content,
                messages=history,
                tools=tool_defs or anthropic.NOT_GIVEN,
            )

            if response.stop_reason == "end_turn":
                text = next(
                    (b.text for b in response.content if hasattr(b, "text")), ""
                )
                return LLMResponse(
                    content=text,
                    tool_calls=None,
                    stop_reason="end_turn",
                    input_tokens=response.usage.input_tokens,
                    output_tokens=response.usage.output_tokens,
                    cache_read_tokens=getattr(response.usage, "cache_read_input_tokens", 0),
                    cache_creation_tokens=getattr(response.usage, "cache_creation_input_tokens", 0),
                )

            if response.stop_reason == "tool_use":
                # Execute tools and feed results back
                history.append({"role": "assistant", "content": response.content})
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        result = await self._dispatch_tool(block.name, block.input)
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(result),
                        })
                history.append({"role": "user", "content": tool_results})
                # Loop continues — next iteration sends tool results back to model

    async def _dispatch_tool(self, name: str, input: dict) -> dict:
        """Injected by each service with its own tool registry."""
        raise NotImplementedError("Tool dispatch must be injected")

    def model_id(self) -> str:
        return self._model

    def context_window(self) -> int:
        context_windows = {
            "claude-opus-4-5-20251101": 200000,
            "claude-sonnet-4-5-20251001": 200000,
            "claude-haiku-4-5-20251001": 200000,
        }
        return context_windows.get(self._model, 200000)
```

### 10.3 Retry and Fallback

```python
# services/shared/llm/retry.py
import asyncio
from anthropic import RateLimitError, APIStatusError

async def with_retry(coro_fn, max_retries=3, base_delay=2.0):
    for attempt in range(max_retries):
        try:
            return await coro_fn()
        except RateLimitError:
            if attempt == max_retries - 1:
                raise
            wait = base_delay * (2 ** attempt)   # Exponential backoff: 2s, 4s, 8s
            await asyncio.sleep(wait)
        except APIStatusError as e:
            if e.status_code >= 500:             # Server error — retry
                await asyncio.sleep(base_delay)
                continue
            raise                                # 4xx — don't retry

# Fallback: if primary Anthropic endpoint fails, fall back to
# configured secondary provider (e.g., Bedrock Anthropic under firm's data-residency terms)
async def with_provider_fallback(primary, fallback, *args, **kwargs):
    try:
        return await primary.complete(*args, **kwargs)
    except Exception as e:
        if fallback:
            logger.warning(f"Primary LLM failed ({e}); using fallback")
            return await fallback.complete(*args, **kwargs)
        raise
```

### 10.4 Context Window Management

```python
# services/shared/llm/context.py

def build_planner_messages(
    exception: dict,
    playbook: dict,
    memory: str,
    rework_reason: str | None,
    provider: LLMProvider,
) -> list[LLMMessage]:
    """
    Manages context window to stay within model limits.
    System prompt + playbook is cached. Memory is truncated if needed.
    """
    system_content = PLANNER_SYSTEM_PROMPT + "\n\nPLAYBOOK:\n" + json.dumps(playbook)
    memory_excerpt = truncate_to_tokens(memory, max_tokens=4000, provider=provider)
    
    user_content = json.dumps({
        "exception": exception,
        "memory_excerpt": memory_excerpt,
        "rework_reason": rework_reason,
    }, indent=2)

    return [
        LLMMessage(role="system", content=system_content),   # cached
        LLMMessage(role="user", content=user_content),        # unique
    ]
```

---

## 11. Complete User Flows

### 11.1 RRM Analyst — Playbook-Eligible Exception Triage

```
1. FINRA SFTP delivers cat_feedback_20260420.dat at 06:30 ET

2. fincomply-ingestion pulls file (SFTP), verifies SHA-256, stores in MinIO/OCI,
   parses 847,293 events, produces to Kafka `fincomply.feedback.parsed`

3. fincomply-dse consumes batch, validates schema, runs 20 classifiers,
   identifies 4 exceptions, writes to PostgreSQL `exceptions` table,
   updates Redis error rate counters (0.87% — below all thresholds),
   produces 4 exception IDs to Kafka `fincomply.exceptions.agent-queue`

4. fincomply-orchestrator picks up exception EC-001 (Late Report, EC class 1,
   PLAYBOOK_ELIGIBLE):
   → State: INGESTED → PLANNING
   → Calls fincomply-planner with exception + playbook + memory
   → Planner (Opus 4.5) produces investigation plan: [get_oms_dropcopy, query_trade_warehouse, query_rulebook_rag]
   → State: PLANNING → EXECUTING
   → Executor (Haiku 4.5) runs tool calls:
       tool: get_oms_dropcopy → OMS shows event created 07:45 ET (after 08:00 deadline)
       tool: query_trade_warehouse → confirms execution timestamp
       tool: query_rulebook_rag → retrieves FINRA Rule 6830(a) text
   → Evidence bundle assembled
   → State: EXECUTING → EVALUATING
   → Evaluator (Sonnet 4.5):
       numeric_block: FALSE (no numeric fields in correction)
       schema_pass: TRUE
       evidence_sufficient: TRUE
       confidence: 0.92
       verdict: READY_FOR_HUMAN
   → State: EVALUATING → ANALYST_QUEUE

5. Analyst sees badge "1 new" on Exception Queue tab in FinComply UI

6. Analyst opens exception EC-001:
   → Left panel: DSE exception object (rule, field, expected, actual, severity)
   → Center: Agent investigation trace (collapsible: Plan → Tool calls → Evidence → Evaluation)
   → Right: Order-event lineage (timeline: order created → event submitted late)
   → Below: Proposed correction (FINRA 6830(a) late-filing — submit with corrected timestamp note)
   → Evaluator confidence gauge: 92%
   → Buttons: [Approve under Playbook] [Reject] [Escalate to Supervisor]

7. Analyst clicks [Approve under Playbook]
   → fincomply-wsp generates WSP evidence record:
       reviewer_id: ANALYST_A123
       reviewer_role: ANALYST
       disposition: APPROVED
       agent_trace_hash: sha256(full_trace)
       corpus_version: v2026.04.1
       hash_chain_prev: <prev_hash>
       record_hash: sha256(record)
   → Redis wsp:chain_head updated
   → WSP PDF queued for generation
   → Correction payload staged in fincomply-integration for firm's CAT reporting pipeline
   → Exception state: ANALYST_QUEUE → APPROVED → SUBMITTED
   → Audit event logged: HUMAN_APPROVED, actor: ANALYST_A123, trace_id: abc123

8. Firm's CAT pipeline picks up correction payload, submits to FINRA CAT
   → CAT returns ACCEPTED
   → fincomply-integration calls back: exception state → CONFIRMED → CLOSED
   → Total MTTR: 38 seconds
```

---

### 11.2 RRM Supervisor — SUPERVISOR_REQUIRED Exception (EC-002, TIF Mismatch)

```
1. Exception EC-002 (TIF code mismatch, SUPERVISOR_REQUIRED) emerges from
   agent loop with verdict: READY_FOR_HUMAN
   → State: SUPERVISOR_QUEUE

2. Supervisor logs in, sees Supervisor Queue tab with badge "2"
   → EC-002 shows: CRITICAL | Rule 6830 | Supervisor Required

3. Supervisor opens EC-002:
   → DSE exception: timeInForce submitted='GTX' expected='IOC' (from OMS)
   → Agent trace: Planner cited Instinet AWC precedent from memory.md
   → Executor evidence: OMS drop copy confirms IOC; FINRA Rule 6830 text retrieved
   → Evaluator: confidence 0.95, numeric_block: FALSE (TIF is an enum, not a number)
   → AWC precedents cited: Instinet 2023 ($3.8M) — same TIF pattern
   → Proposed correction: correct timeInForce from GTX to IOC

4. Supervisor reviews, confirms OMS source of truth matches, clicks [Approve]
   → Justification modal: pre-filled with rule citation and playbook reference
   → Supervisor adds: "Confirmed OMS drop copy. System configuration error in order routing."
   → [Confirm Approval]

5. fincomply-wsp generates WSP record:
       reviewer_id: SUPERVISOR_S456
       reviewer_role: SUPERVISOR
       disposition: APPROVED
       override_notes: NULL (standard approval, not an override)
       awc_precedents_cited: ["Instinet LLC 2023"]

6. Correction routes to firm's CAT reporting pipeline
   → Exception: SUPERVISOR_QUEUE → APPROVED → SUBMITTED → CONFIRMED → CLOSED
   → Total MTTR: 4 min 12 sec (including supervisor review time)
```

---

### 11.3 CCO — Daily Dashboard Review

```
1. CCO opens FinComply at 09:00 ET
   → CCO Dashboard loads (role: cco — read-only access to all views)

2. Error Rate Panel (top of page):
   → Rolling 30-day gauge: 1.2% (YELLOW — above target of 1% but below 3%)
   → Rolling 7-day gauge: 0.87% (GREEN)
   → Threshold lines shown: 1.0% / 3.0% / 4.5% / 5.0%

3. Calendar Heatmap (below gauge):
   → April shown as calendar grid
   → Most days GREEN (≤1%)
   → April 7 shows YELLOW (1.8% — volume spike day)
   → April 7 clicked → drilldown: exception breakdown for that day
     "487 exceptions: EC-003 (leaves qty) dominant, post-market session"

4. Exception Volume Chart:
   → 30-day line chart showing daily exception volume vs. rolling average
   → April 7 spike clearly visible

5. Top Exception Classes:
   → Bar chart: EC-001 (Late Report) 38% of all exceptions
   → EC-002 (TIF mismatch) 22%
   → EC-003 (Leaves qty) 19%

6. Open Backlog Widget:
   → 2 exceptions in SUPERVISOR_QUEUE older than 4 hours
   → CCO clicks → reads detail (read-only; cannot approve)

7. CCO exports monthly summary → auto-generated PDF report → downloaded
   → Report covers: error rate trend, exception breakdown, WSP evidence count,
     supervisor SLA compliance, rapid remediation compliance rate
```

---

### 11.4 FINRA Examiner — Read-Only Audit Review

```
1. Firm provisions examiner access:
   → Admin creates examiner user with role='examiner'
   → Access is time-limited (configurable: 30-day default)
   → Date range locked to examination scope

2. Examiner logs in via firm-provisioned credentials
   → Lands on Examiner Audit Pane (only view accessible to examiner role)

3. Examiner searches: "exceptions where rule_citation LIKE '%6830%' AND date BETWEEN 2026-01-01 AND 2026-03-31"

4. Results: 14,823 exceptions in scope
   → Examiner sorts by severity DESC
   → Selects sample of 50 CRITICAL exceptions

5. For each selected exception, examiner views:
   → DSE exception object (rule, field, expected, actual)
   → Full agent trace (Planner plan → Executor tool calls → Evaluator verdict)
   → Human gate disposition (who approved, timestamp)
   → WSP evidence record (JSON + PDF download link)
   → Hash chain integrity status (✓ green = chain intact)
   → Submission result (ACCEPTED/REJECTED from CAT)

6. Examiner runs hash chain verification:
   → POST /api/v1/wsp/chain-verify?from=2026-01-01&to=2026-03-31
   → Returns: { "verified": true, "records_checked": 14823, "broken_links": 0 }

7. Examiner exports audit package:
   → Selects 50 exception IDs
   → POST /api/v1/audit/export { exception_ids: [...], format: "zip" }
   → ZIP downloaded: contains JSON + PDF for each exception with full trace
```

---

## 12. Implementation Plan

### Phase 1 — Core Infrastructure (Weeks 1–8)

**Goal:** Runnable skeleton. All 14 services start. Database migrated. Kafka topics created. Local Docker Compose works end-to-end.

**Deliverables:**
- Repository structure (monorepo under `services/`)
- `docker-compose.yml` with all services
- PostgreSQL schema + Alembic migrations
- Kafka topic creation scripts
- MinIO bucket setup
- `fincomply-api`: health endpoint, JWT auth (mock mode), RBAC skeleton
- `fincomply-ui`: Vite scaffold, basic exception queue (static data)
- `fincomply-ingestion`: SFTP pull (mock), file parse (fixture format), Kafka produce
- CI/CD: GitHub Actions lint + test pipeline

**Demo at end of Phase 1:** `docker compose up` produces a running system. Mock feedback file drops trigger ingestion. Health endpoints return 200.

---

### Phase 2 — DSE (Weeks 9–16)

**Goal:** All 20 exception classifiers implemented. Error rate calculation live. DSE tested against real CAT feedback file samples.

**Deliverables:**
- `fincomply-dse`: all 20 classifiers with unit tests (≥99% precision target)
- Exception schema validation (CAT Technical Specifications)
- Redis error rate counters (atomic INCR)
- 4.5% alert threshold → Kafka `fincomply.alerts`
- `fincomply-api`: exception CRUD endpoints (list, get, state)
- `fincomply-ui`: exception queue with real data, filters by class/severity/state
- Dashboard: error rate gauge (reads from Redis)

**Demo at end of Phase 2:** Drop a real-format feedback file. DSE classifies exceptions correctly. Exception queue shows results. Error rate gauge updates.

---

### Phase 3 — Agent Loop (Weeks 17–28)

**Goal:** Full Planner → Executor → Evaluator loop live with real Anthropic API calls. Numeric hard block enforced.

**Deliverables:**
- `fincomply-planner`: Claude Opus 4.5 integration, playbook loading, prompt caching
- `fincomply-executor`: Claude Haiku 4.5 integration, all 17 tools implemented (SQL, RAG, NIST, etc.)
- `fincomply-evaluator`: Claude Sonnet 4.5 integration, numeric hard block, confidence scoring
- `fincomply-orchestrator`: 3-loop retry logic, timeout (3 min), AGENT_FAILED state
- `fincomply-rag`: pgvector index seeded with FINRA/SEC/AWC corpus, hybrid retrieval
- `fincomply-memory`: sessions.md + memory.md persistence, daily consolidation
- `fincomply-clock`: NIST API integration, real-time drift check, T+1 batch
- Mock Databricks → real Databricks connector (configurable)

**Demo at end of Phase 3:** Exception flows from feedback file through full agent loop. Planner produces plan, Executor runs 4-5 tool calls, Evaluator scores ≥0.7, exception moves to ANALYST_QUEUE or SUPERVISOR_QUEUE.

---

### Phase 4 — Human Gate & WSP (Weeks 29–36)

**Goal:** Full human approval workflow. Immutable WSP evidence with hash chain. PDF generation.

**Deliverables:**
- `fincomply-api`: approve/reject/escalate/override endpoints with RBAC
- `fincomply-wsp`: WSP record creation, SHA-256 hash chain, PDF rendering (WeasyPrint)
- `fincomply-ui`:
  - Exception detail view: agent trace panel, proposed correction, approve/reject buttons
  - Supervisor queue: escalated exceptions, override flow with justification modal
  - WSP evidence pane: JSON viewer + PDF download + hash chain status
  - Rulebook chat: RAG query interface (read-only)
- `fincomply-integration`: OTC correction routing (`OTCCorrectionPackage`), downstream webhook
- Rapid Remediation deadline tracking + alerts

**Demo at end of Phase 4:** Full user flow: analyst reviews exception → approves → WSP record generated → PDF downloadable → correction staged → OTC correction routed. Supervisor flow: exception escalated → supervisor reviews → approves with justification → WSP with override flag.

---

### Phase 5 — CCO Dashboard, Audit & Examiner Pane (Weeks 37–42)

**Goal:** Complete monitoring, reporting, and audit surfaces.

**Deliverables:**
- `fincomply-dashboard`: rolling error rate, calendar heatmap, volume chart, top exception classes
- `fincomply-ui`:
  - CCO Dashboard: all chart components, heatmap calendar, quarterly report generation
  - Audit Pane: full exception audit trail, hash chain verification
  - Examiner Pane: time-scoped read-only access, audit package export
  - Admin: playbook management, RAG change proposal review, user management
- Monthly WSP rollup (automated, supervisor-certifiable)
- Quarterly CCO risk report (auto-generated PDF)
- RAG change proposal workflow (crawler → proposal → approval UI → corpus update)

**Demo at end of Phase 5:** CCO dashboard shows real-time error rate + heatmap. Examiner logs in with time-limited credentials, searches exceptions, downloads audit package. Admin approves a rulebook change proposal.

---

### Phase 6 — Production Hardening & OCI Deployment (Weeks 43–52)

**Goal:** Production-ready deployment on OCI. Performance validated at scale. Security audit complete.

**Deliverables:**
- Helm charts for all 14 services
- OKE cluster setup (3 node pools)
- OCI Vault secret provisioning + CSI driver
- OCI Streaming (Kafka) + OCI PostgreSQL + OCI Cache configuration
- HPA rules deployed and tested
- Load testing: 8M events/day simulation, <60s p95 verified
- Security: NetworkPolicy enforcement, mTLS between services, penetration test
- Observability: Prometheus + Grafana dashboards, Grafana Loki log aggregation, PagerDuty alerts
- Disaster recovery: RTO <15 min verified (kill primary DB → standby takes over)
- Audit: external security review of WSP hash chain integrity
- GitHub Actions → OCI Container Registry → OKE rolling deployment

**Demo at end of Phase 6:** Full production deployment on OCI. Load test with 8M events processed. Error rate monitor shows live data. All 6 personas can complete their user flows end-to-end. Examiner pane accessible with time-limited credentials.

---

## 13. Directory Structure

```
fincomply/
├── services/
│   ├── api/                    # FastAPI gateway
│   │   ├── Dockerfile
│   │   ├── main.py
│   │   ├── auth/
│   │   │   ├── saml.py
│   │   │   └── rbac.py
│   │   ├── routes/
│   │   │   ├── exceptions.py
│   │   │   ├── wsp.py
│   │   │   ├── dashboard.py
│   │   │   ├── audit.py
│   │   │   └── chat.py
│   │   └── models/
│   ├── ingestion/              # SFTP + Kafka producer
│   │   ├── Dockerfile
│   │   ├── worker.py
│   │   └── parsers/
│   │       └── finra_feedback.py
│   ├── dse/                    # Deterministic Scoring Engine
│   │   ├── Dockerfile
│   │   ├── engine.py
│   │   ├── schema_validator.py
│   │   ├── error_rate.py
│   │   └── classifiers/
│   │       ├── registry.py
│   │       ├── ec001_late_report.py
│   │       ├── ec002_tif_mismatch.py
│   │       ├── ... (ec003 through ec020)
│   │       └── ec020_inter_firm_route.py
│   ├── orchestrator/           # Agent loop coordinator
│   │   ├── Dockerfile
│   │   ├── loop.py
│   │   └── consumer.py
│   ├── planner/                # Claude Opus 4.5
│   │   ├── Dockerfile
│   │   ├── agent.py
│   │   └── prompts.py
│   ├── executor/               # Claude Haiku 4.5 + tools
│   │   ├── Dockerfile
│   │   ├── agent.py
│   │   └── tools/
│   │       ├── registry.py
│   │       ├── databricks.py
│   │       ├── security_master.py
│   │       ├── mpid.py
│   │       ├── nist_clock.py
│   │       ├── options_legs.py
│   │       ├── auction.py
│   │       └── ... (all 17 tools)
│   ├── evaluator/              # Claude Sonnet 4.5
│   │   ├── Dockerfile
│   │   ├── agent.py
│   │   └── prompts.py
│   ├── wsp/                    # WSP evidence + PDF
│   │   ├── Dockerfile
│   │   ├── wsp_service.py
│   │   ├── hash_chain.py
│   │   └── templates/
│   │       └── wsp_evidence.html.j2
│   ├── rag/                    # Rulebook RAG + crawler
│   │   ├── Dockerfile
│   │   ├── retrieval.py
│   │   ├── crawler.py
│   │   └── embeddings.py
│   ├── memory/                 # sessions.md + memory.md
│   │   ├── Dockerfile
│   │   └── memory_service.py
│   ├── clock/                  # NIST clock-sync
│   │   ├── Dockerfile
│   │   ├── realtime.py
│   │   └── batch.py
│   ├── dashboard/              # Pre-computed metrics
│   │   ├── Dockerfile
│   │   └── aggregator.py
│   ├── integration/            # Upstream/downstream connectors
│   │   ├── Dockerfile
│   │   └── connectors/
│   │       ├── upstream.py
│   │       └── downstream.py
│   ├── ui/                     # React + TypeScript SPA
│   │   ├── Dockerfile
│   │   ├── package.json
│   │   ├── vite.config.ts
│   │   └── src/
│   │       ├── pages/
│   │       │   ├── ExceptionQueue.tsx
│   │       │   ├── ExceptionDetail.tsx
│   │       │   ├── SupervisorQueue.tsx
│   │       │   ├── CCODashboard.tsx
│   │       │   ├── WSPEvidence.tsx
│   │       │   ├── AuditPane.tsx
│   │       │   ├── ExaminerPane.tsx
│   │       │   └── RulebookChat.tsx
│   │       ├── components/
│   │       │   ├── AgentTracePanel.tsx
│   │       │   ├── ErrorRateGauge.tsx
│   │       │   ├── CalendarHeatmap.tsx
│   │       │   ├── ExceptionTimeline.tsx
│   │       │   ├── WSPHashChain.tsx
│   │       │   └── ApprovalModal.tsx
│   │       └── api/            # TanStack Query hooks
│   └── shared/
│       ├── llm/
│       │   ├── provider.py
│       │   ├── claude_provider.py
│       │   └── retry.py
│       └── db/
│           ├── connection.py
│           └── models.py
├── db/
│   ├── init.sql                # Trigger definitions, extension installs
│   └── migrations/             # Alembic migrations
├── helm/
│   └── fincomply/
│       ├── Chart.yaml
│       ├── values.yaml
│       ├── values-oci.yaml
│       └── templates/
├── mocks/
│   ├── nist/                   # Mock NIST time server
│   └── databricks/             # Mock Databricks SQL
├── test-data/
│   ├── feedback-files/         # SFTP drop folder (local)
│   └── sample-feedback/        # Fixture CAT feedback files
├── scripts/
│   ├── seed_playbooks.py
│   ├── seed_corpus.py
│   └── seed_test_data.py
├── k8s/
│   ├── hpa/
│   ├── network-policy/
│   └── namespace.yaml
├── .github/
│   └── workflows/
│       └── deploy.yml
├── .env.example
├── .gitignore                  # Must include: .env, *.pyc, __pycache__
├── docker-compose.yml
├── PRD.md
└── ARCHITECTURE.md             # This document
```

---

*FinComply Architecture v1.0 — Public reference architecture — No confidential data*

*Planned by: FinComply Planner Agent (Claude Opus 4.5)*  
*Executed by: FinComply Executor (Claude Sonnet 4.6 — Claude Code)*  
*Reviewed by: FinComply Evaluator Agent (Claude Haiku 4.5)*
