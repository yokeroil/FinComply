# FinComply — Product Requirements Document
## AI-Powered CAT Regulatory Reporting Agent

**Version:** 1.0  
**Date:** 2026-04-20  
**Status:** Draft — Pending Governance Approval  
**Owner:** Compliance Technology  
**Build Partner:** Markets Technology  
**Main Stakeholder:** Compliance Business / CCO Office  

> **Provenance Notice:** FinComply is a public, firm-agnostic reference architecture for CAT compliance automation. It is based on an internal on-prem AI regulatory agent designed by the author, re-architected and generalized for public deployment with no confidential internal data, logic, or IP included. Any firm-specific metrics used for sizing are anonymized.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Business Success Metrics](#3-business-success-metrics)
4. [Personas & User Journeys](#4-personas--user-journeys)
5. [Technical Success Metrics](#5-technical-success-metrics)
6. [MVP vs v2 vs v3 Scope](#6-mvp-vs-v2-vs-v3-scope)
7. [Technical Architecture](#7-technical-architecture)
8. [20 Exception Classifiers](#8-20-exception-classifiers)
9. [UI Specifications](#9-ui-specifications)
10. [Corner Cases](#10-corner-cases)
11. [Non-Functional Requirements](#11-non-functional-requirements)
12. [Security & Compliance](#12-security--compliance)
13. [Infrastructure & Deployment](#13-infrastructure--deployment)
14. [Budget & ROI](#14-budget--roi)
15. [Governance & Ownership](#15-governance--ownership)
16. [Roadmap & Milestones](#16-roadmap--milestones)
17. [Appendices](#17-appendices)

---

## 1. Executive Summary

FinComply is an internal AI regulatory-reporting agent designed for the Regulatory Reporting Management (RRM) function at broker-dealer firms subject to FINRA CAT reporting obligations under the Rule 6800 series. It is a **deterministic-first, LLM-augmented, human-gated** system that closes the reconcile-classify-correct loop on CAT exceptions — the precise bottleneck responsible for the majority of FINRA CAT enforcement actions from 2022–2025.

FinComply is **not** a pre-submission validator alone. Its MVP closes the full post-submission loop: ingest FINRA feedback files → reconcile against internal blotter → classify exceptions by rule violation → plan and execute an investigation → generate a correction — all gated by a human supervisor before any correction reaches a regulatory submission channel.

The system is designed for firms processing **500K–2M CAT-reportable events per day** under normal conditions and **3–8M on spike days**, with an existing CAT Error Rate of **1–3% baseline** that spikes to **4–6%** during volume events — uncomfortably close to the CAT NMS Plan's maximum error rate referenced in FINRA Rule 6893(c) (confirm the current figure before quoting). The target is ≤1% steady-state, ≤3% on spike days, with an internal early-warning alert configured below the Plan's maximum.

FinComply is deployable on-prem or in a private cloud (US data residency required). The demo reference deployment targets Oracle Cloud Infrastructure. In the public reference build the LLM backbone is Claude Haiku 4.5 (Executor), Opus 4.5 (Planner), and Sonnet 4.5 (Evaluator); any firm-approved LLM is swappable in via the provider abstraction layer.

---

## 2. Problem Statement

### 2.1 Regulatory Context

FINRA Rule 6830 requires broker-dealers to report order events to the CAT Central Repository accurately and on time. Rule 6893(c) holds a member out of compliance if its errors exceed the maximum Error Rate set under the CAT NMS Plan; Rule 6893(d) adds firm-specific Compliance Thresholds. Breaching either triggers regulatory scrutiny and, as demonstrated by recent FINRA enforcement actions, significant monetary sanctions:

| Firm | AWC Date | Sanction | Root Cause |
|---|---|---|---|
| Instinet | 2023 | $3.8M | Late and inaccurate reporting across ~180 CAT error types (share quantity, handling instructions, department type, display flags, timestamps); supervisory deficiencies |
| Citadel Securities | 2024 | $1.0M | ~42.2B inaccurate equity and option events across 33 error types; largest was "0" not reported in leaves quantity on fully canceled orders (31.2B) |
| IMC Financial Markets | 2024 | $1.2M | ~7.5B events with time-in-force "GTX" instead of "IOC"; no WSPs for CAT reporting |

These enforcement actions share a common structural failure: the **reconcile-classify-correct loop** — not initial event generation — is the bottleneck. Manual processes cannot keep pace with volume spikes, correction deadlines, and the supervisory sign-off chain required under Rule 3110.

### 2.2 Current State (Reference Firm Baseline)

| Metric | Value |
|---|---|
| RRM team size | 17 FTE (8 analysts, 6 senior analysts, 3 supervisors) |
| Daily exception volume (normal) | 500,000 – 2,000,000 |
| Daily exception volume (spike) | 3,000,000 – 8,000,000 |
| CAT Error Rate (steady-state) | 1–3% |
| CAT Error Rate (spike day) | 4–6% |
| CAT NMS Plan maximum error rate (Rule 6893(c)) | Confirm current figure |
| Current correction cycle (MTTR) | 4–12 hours end-to-end |
| Current WSP evidence generation | Manual, post-hoc |
| Rapid Remediation compliance | Inconsistent on spike days |
| Existing automation layer | Alteryx workflows; ~1 month dev cycle per new exception type; ~36 workflows/year throughput; maintained by a separate dev team not under RRM control; 20-year-old base workflows with coverage gaps |

### 2.3 The Bottleneck

The firm operates two parallel bottlenecks that compound on spike days:

**Bottleneck 1 — Alteryx development cycle:** New or updated exception types require new Alteryx workflows. Each workflow takes approximately one month to develop, justify, and deploy through the internal dev queue. RRM is a client of the dev team, not its owner. When an exception type is not yet covered, analysts handle it manually until a workflow ships. At ~36 workflows per year, coverage inevitably lags regulatory change.

**Bottleneck 2 — Per-exception human gate:** Rule 3110 mandates supervisory review before any correction reaches a regulatory submission channel. This gate is a regulatory requirement, not an inefficiency. Even fully automated classification still requires human sign-off per exception. The gate itself is correct; what is rate-limited is the time and effort each human gate action consumes.

The current per-exception workflow is:

```
FINRA feedback file arrives (T+1)
    → RRM analyst manually downloads and parses
    → Cross-references internal blotter (Databricks SQL, manual query)
    → Identifies rule violation category (manual rule lookup or Alteryx output)
    → Drafts correction (manual field editing for uncovered types; Alteryx-assisted for covered)
    → Routes to supervisor for Rule 3110 sign-off
    → Supervisor reviews, approves or sends back
    → Analyst resubmits via CAT Reporter Portal
    → WSP evidence record drafted manually, filed
```

On spike days, both bottlenecks activate simultaneously. The Alteryx layer partially handles covered exception types but cannot scale to 3–8M exceptions without the human gate becoming the rate limiter. For exception types not yet covered by Alteryx, analysts carry the full 20–45 minute per-exception load manually. The firm risks breaching the 5% error-rate ceiling not because of systematic reporting failures, but because **correction capacity is rate-limited by both the Alteryx dev queue and per-exception human throughput**.

### 2.4 The Gap FinComply Closes

FinComply addresses both bottlenecks without eliminating either correctly:

- **Alteryx dev cycle:** New exception types get operative playbooks in hours, not months. The system reads the FINRA rule, maps it to the correction schema, and produces an executable playbook without a separate dev engagement. Coverage keeps pace with regulatory change.
- **Per-exception human gate:** The Rule 3110 human gate is preserved as a regulatory requirement. FinComply reduces the time and cognitive load of each gate action — from 20–45 minutes of manual lookup and drafting to a 3–5 minute structured review — by supplying the analyst with a pre-assembled investigation trace, a DSE-validated correction, and a rule citation before the human opens the exception. The human decides; FinComply does the preparation.

The result: parallelized exception triage at scale, auto-generated WSP evidence, and a Rule 3110-compliant supervisory workflow that does not make humans the throughput ceiling.

---

## 3. Business Success Metrics

### 3.1 Primary Metrics

| Metric | Baseline | Target (MVP) | Target (Steady-State) |
|---|---|---|---|
| CAT Error Rate (steady-state) | 1–3% | ≤2% | ≤1% |
| CAT Error Rate (spike day) | 4–6% | ≤4% | ≤3% |
| Internal alert threshold | None | 4.5% (triggers early warning) | 4.5% |
| Exception MTTR (triage to correction queued) | 4–12h | ≤60 min | ≤30 min |
| Rapid Remediation compliance rate | Inconsistent | ≥95% | ≥99% |
| WSP evidence auto-generation rate | ~0% | ≥95% of closed exceptions | ≥99% |
| WSP audit pass rate | Baseline TBD | ≥98% | ≥99% |
| Rule 3110 supervisory review SLA (≤24h) | Inconsistent | ≥90% | ≥99% |

### 3.2 ROI Metrics

| Metric | Estimate |
|---|---|
| Fine avoidance per avoided enforcement action | ~$1M – $3.8M (Citadel, IMC, Instinet AWC precedents), plus remediation and external counsel costs |
| RRM FTE efficiency gain | 40–60% reduction in manual exception hours |
| External counsel hours during FINRA exams | 30–50% reduction (automated audit trail) |
| Year-1 build cost | $4–6M fully loaded |
| 3-year TCO | $8–12M |
| Payback period | Re-derive: a single avoided fine (~$1M–$3.8M) offsets ~15–95% of the $4–6M Year-1 cost; payback rests mainly on FTE efficiency (40–60%) and remediation cost avoided |

### 3.2a LLM API Cost Model

Token volume is driven by exception count, not event count. At 1% error rate on 2M daily events: ~20,000 exceptions (normal day). At 1% on 8M spike events: ~80,000 exceptions.

**Per-exception token estimate (Planner call to Opus):**

| Component | Tokens |
|---|---|
| Exception object (input) | ~1,500 |
| Playbook (input, cached) | ~2,000 |
| Agent memory excerpt (input, cached) | ~1,000 |
| RAG context (input) | ~3,000 |
| Plan output (output) | ~800 |
| **Total per Planner call** | **~8,300** |

Executor (Haiku, multiple tool calls): ~15,000 tokens per exception. Evaluator (Sonnet): ~6,000 tokens per exception.

**Daily API cost estimate:**

| Day type | Exceptions | Planner (Opus) | Executor (Haiku) | Evaluator (Sonnet) | Total (est.) |
|---|---|---|---|---|---|
| Normal (2M events, 1% error) | 20,000 | ~$1,300 | ~$150 | ~$300 | **~$1,750/day** |
| Spike (8M events, 1% error) | 80,000 | ~$5,200 | ~$600 | ~$1,200 | **~$7,000/day** |
| Spike (8M events, 4% error) | 320,000 | ~$20,800 | ~$2,400 | ~$4,800 | **~$28,000/day** |

*Estimates based on Anthropic published pricing (2026); subject to change. Does not include prompt cache discounts.*

**Cost mitigation strategy (reduces estimates by 60–80%):**

1. **Prompt caching:** Playbook and agent memory are static per exception class. Cache these as ephemeral prefixes. Haiku and Sonnet cache discounts apply immediately.
2. **Haiku-first routing:** Simple playbook-eligible exceptions (TIF code mismatch, leaves-quantity error with clear DSE match) route to Haiku for all three agent roles, not just Executor. Opus reserved for SUPERVISOR_REQUIRED and novel exception types. Target: 70% of exceptions processed Haiku-only.
3. **DSE-only path:** Exceptions where DSE classification confidence ≥ 99.9% AND correction is a single field substitution can skip the agent loop entirely. The correction is DSE-generated and routes directly to the human gate. Target: 40% of exceptions on the DSE-only path.
4. **Batch processing off-peak:** Non-urgent exceptions (low severity, not near T+1 deadline) are queued for off-peak processing at lower API demand.

**Post-mitigation estimate (normal day):** ~$350–700/day. **Spike day (1% error rate):** ~$1,400–2,800/day. These are well within 3-year TCO envelope.

### 3.3 CCO Dashboard KPIs (Rolling)

- 30-day trailing CAT Error Rate (rolling window configurable)
- Daily error rate in calendar heatmap view (color-coded: green ≤1%, yellow 1–3%, orange 3–4.5%, red >4.5%)
- Exception MTTR by exception class
- Correction resubmission success rate
- Rapid Remediation window compliance rate
- Supervisor sign-off SLA compliance
- Evaluator block rate (agent-generated corrections rejected by evaluator before human review)
- Open exception backlog age distribution

---

## 4. Personas & User Journeys

### 4.1 Persona: RRM Exception Analyst

**Profile:** Junior to mid-level compliance professional. Handles first-line triage of CAT feedback exceptions. Executes pre-approved playbooks for playbook-eligible exceptions. Escalates supervisor-required exceptions with investigation evidence.

**Primary workflow — Playbook-Eligible Exception:**
1. Logs into FinComply Exception Queue
2. Sees prioritized exception list; filters by exception class, severity, status
3. Opens an exception → reads agent-generated investigation summary and rule citation
4. Reviews proposed correction (all numeric values DSE-sourced, not LLM-generated)
5. Approves correction under pre-approved playbook authority
6. System generates WSP evidence record, routes correction to submission channel
7. Exception status updates to "Correction Submitted — Pending CAT Confirmation"

**Primary workflow — Supervisor-Required Exception:**
1. Opens exception → sees "Supervisor Sign-Off Required" flag
2. Reviews agent investigation trace for completeness
3. Adds analyst notes, routes to supervisor queue
4. Monitors for supervisor disposition

**Pain points addressed:** Eliminates manual FINRA feedback file parsing, manual blotter cross-reference, and manual rule lookup for exception types not yet covered by Alteryx workflows. For covered types, reduces per-exception handling time from ~20–45 minutes to ~3–5 minutes by delivering a pre-assembled investigation trace and DSE-validated correction to the analyst before they open the exception. Preserves the Rule 3110 human gate — the analyst still decides, but decides faster and with structured evidence.

---

### 4.2 Persona: RRM Supervisor

**Profile:** Senior compliance professional with Rule 3110 sign-off authority. Reviews and approves corrections for supervisor-required exception classes. Conducts monthly WSP rollups and quarterly CCO briefings.

**Primary workflow — Exception Sign-Off:**
1. Logs into Supervisor Queue (filtered to supervisor-required exceptions)
2. Reviews exception: rule citation, agent investigation trace, proposed correction, evaluator verdict (GREEN / YELLOW / RED + reason), DSE recomputed values
3. Approves, rejects, or overrides correction
4. System generates immutable Rule 3110 WSP evidence record: reviewer ID, timestamp, sample definition, disposition, rule cited, agent trace hash
5. Approved correction routes to submission channel; rejected loops back to analyst

**Primary workflow — Monthly WSP Rollup:**
1. Opens WSP Evidence module → selects reporting period
2. Reviews auto-generated monthly rollup: exception volume by class, correction rate, supervisory review SLA compliance, rule citations
3. Approves rollup, which is auto-signed and archived with cryptographic hash
4. Exports PDF for Compliance Business review

**Pain points addressed:** Eliminates manual WSP documentation. Supervisor focuses on judgment calls, not paperwork. Immutable hash chain provides defensible audit trail for FINRA examiners.

---

### 4.3 Persona: CCO Office

**Profile:** Chief Compliance Officer and deputies. Monitors firm-wide regulatory risk posture. Receives quarterly enforcement-risk reports. Has veto authority on FinComply scope changes.

**Primary workflow — Daily Monitoring:**
1. Reviews CCO Dashboard: rolling error rate, daily calendar heatmap, open exception backlog
2. Receives automated alert if error rate approaches 4.5% threshold
3. Reviews trending reports: error rate by exception class, by venue, by trading session

**Primary workflow — Quarterly Risk Report:**
1. FinComply generates quarterly CCO risk report: error rate trend, enforcement precedent comparison (AWC decisions from rulebook RAG), fine-exposure estimate, top 5 exception classes by volume, remediation SLA compliance
2. CCO reviews, annotates, and certifies
3. Report archived to audit repository

**Pain points addressed:** Replaces ad-hoc manual reporting with continuous, structured risk monitoring. CCO has real-time visibility into whether the firm is trending toward a reportable breach.

---

### 4.4 Persona: Internal Auditor

**Profile:** Reviews FinComply's own operation as part of the firm's internal audit program. Needs to verify that the agent's decisions are explainable, documented, and compliant with the firm's WSP.

**Access:** Read-only audit pane. Full access to immutable event log, WSP evidence records, agent trace hashes, evaluator confidence scores, DSE computation logs.

**Primary workflow:**
1. Opens audit pane, searches by date range, exception class, or event ID
2. Pulls full audit trail for a specific exception: DSE output → planner plan → executor evidence bundle → evaluator verdict → human gate disposition → WSP evidence record
3. Verifies cryptographic hash chain integrity
4. Exports audit package for review

---

### 4.5 Persona: Trader (Self-Service, v2)

**Profile:** Equity or options trader who wants to understand why a specific order was flagged in CAT feedback. Read-only. No access to the correction workflow.

**Access tier:**
- Junior traders: own desk orders only
- Senior traders / desk heads: full desk

**Primary workflow (v2 — Teams-embedded):**
1. Sends natural-language query in Teams: "Why was order ORD-20260315-8843 flagged?"
2. FinComply agent responds with: rule citation, field that failed, expected vs actual value, order-event lineage (parent → child → route → execution), suggested resolution (informational only)
3. Trader can ask follow-up questions; agent cites rule text from RAG corpus

---

### 4.6 Persona: FINRA Examiner (Read-Only Audit Pane)

**Profile:** FINRA examiner conducting a CAT compliance examination. Needs read-only access to exception records, correction history, WSP evidence, and agent decision logs.

**Access:** Dedicated read-only examiner view. Firm provisions time-limited access per examination request.

**Primary workflow:**
1. Examiner accesses read-only audit pane via firm-provisioned credentials
2. Queries exception records by date range, rule, event ID, or FDID
3. Views full agent trace, DSE computation log, WSP evidence record, human gate disposition
4. Exports selected records in FINRA-standard format

---

## 5. Technical Success Metrics

### 5.1 Performance

| Metric | Target |
|---|---|
| Exception triage p95 latency (feedback ingest → correction queued for human) | < 60 seconds |
| Exception triage p50 latency | < 20 seconds |
| Feedback file ingestion throughput | ≥ 10M events/hour |
| Agent plan generation latency (Planner) | < 10 seconds |
| Executor tool call completion p95 | < 30 seconds |
| Evaluator assessment latency | < 15 seconds |

### 5.2 Accuracy

| Metric | Target |
|---|---|
| DSE classification precision (per exception class) | ≥ 99% |
| LLM classification recall (20-exception set) | ≥ 95% |
| Numeric hallucination rate (LLM writing numbers into submissions) | 0% (hard block by evaluator) |
| Schema pass rate (DSE pre-submission validator) | ≥ 99.5% |
| Agent plan success rate (plan executes without tool failure) | ≥ 97% |
| Evaluator block rate (corrections blocked before human review) | Tracked; target < 5% false positives |
| False negative rate (exceptions missed by DSE) | < 0.5% |

### 5.3 Agent Memory & Learning

| Metric | Target |
|---|---|
| sessions.md write latency after session close | < 5 seconds |
| memory.md consolidation cycle | Daily (configurable) |
| Past-session retrieval accuracy (agent cites correct prior context) | ≥ 98% |
| Rule-update detection latency (public source change → proposal) | ≤ 24 hours |

### 5.4 Resilience

| Metric | Target |
|---|---|
| System availability | 99.9% during market hours (6:00 AM – 8:00 PM ET) |
| Graceful degradation on CAT feedback file delay | Yes — queue with backpressure, no data loss |
| LLM vendor outage fallback | DSE continues operating; agent functions degraded, not failed |
| Recovery time objective (RTO) | < 15 minutes |
| Recovery point objective (RPO) | < 5 minutes |

---

## 6. MVP vs v2 vs v3 Scope

### 6.1 MVP (v1) — Closed-Loop CAT Post-Submission Reconciliation

**Release target:** Month 1–12

**In scope:**
- All 20 exception classifiers (FINRA 6800 series + 6622 + 6380A/B + 6470)
- Listed equity options: single-leg and multi-leg (no OTC/exotic)
- DSE (Deterministic Scoring Engine) with full schema validator
- Planner → Executor → Evaluator agent loop
- sessions.md + memory.md persistent agent memory
- Rulebook RAG (FINRA, SEC, CAT NMS Plan, AWC decisions)
- Human Gate with tiered authorization (supervisor vs. playbook)
- WSP evidence system (JSON/Parquet + PDF output)
- T+0 pre-submission validation
- T+1 post-submission reconciliation
- Feedback file ingestion (SFTP from FINRA)
- Clock-sync: NIST API, hybrid real-time + T+1 batch
- CCO Dashboard (rolling error rate + calendar heatmap)
- Supervisor approval workflow with immutable WSP evidence
- Internal audit read-only pane
- FINRA examiner read-only pane
- Databricks SQL integration (trade warehouse)
- Optional surveillance system integration (upstream ingestion + downstream emission)
- Error Rate trending with 4.5% early-warning alert
- 90-day feedback archival
- Monthly WSP rollup
- Quarterly CCO risk report (automated generation)

**Not in scope (MVP):**
- Trader self-service chat (v2)
- Teams/Slack embedding (v2)
- CAIS (v2)
- Blue Sheets / EBS (v2)
- Large Trader Reporting — SEC Rule 13h-1 (v2)
- 15c3-5 pre-trade risk controls (v2)
- OTC options / exotic structures (v2)
- Index options (v2)
- Reg SHO locate/close-out recordkeeping (v3)

---

### 6.2 v2 — Extended Coverage & Self-Service

**Release target:** Month 13–24

**Additions:**
- Trader self-service chat — Teams-embedded agent
  - Junior traders: own desk scope
  - Senior traders / desk heads: full desk scope
  - Read-only; no submission access
- CAIS (Customer and Account Information System) — separate submission cadence and schema
- Blue Sheets / Electronic Blue Sheets (EBS) — SEC/FINRA request-driven workflow
- Large Trader Reporting — SEC Rule 13h-1 (Form 13H + LTID tracking + EBS linkage)
- 15c3-5 pre-trade risk controls monitoring — alert generation, not pre-trade enforcement
- OTC options — listed OTC equity options (non-exotic)
- Index options — single-leg
- Expanded CCO dashboard: cross-regulation risk view, CAIS reconciliation pane
- Enhanced entitlement layer for trader self-service

---

### 6.3 v3 — Advanced Coverage & Open Ecosystem

**Release target:** Month 25–36

**Additions:**
- Reg SHO locate/close-out recordkeeping — daily locate log, close-out exception detection
- Exotic structured products options — firm-configurable schema extensions
- Index options multi-leg
- Public API for third-party integration
- Multi-firm deployment orchestration (for firms running multiple legal entities)
- Advanced model fine-tuning pipeline on firm-specific exception history

---

## 7. Technical Architecture

### 7.1 Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FinComply Platform                          │
│                                                                     │
│  ┌──────────────┐    ┌──────────────────────────────────────────┐  │
│  │  Ingestion   │    │        Deterministic Scoring Engine      │  │
│  │  Pipeline    │───▶│  (DSE) — Schema Validator + Classifier   │  │
│  │  (SFTP/API)  │    │  + Error Rate Calculator                 │  │
│  └──────────────┘    └─────────────────┬────────────────────────┘  │
│                                        │ Exception Object           │
│                       ┌────────────────▼────────────────────────┐  │
│                       │         Planner Agent (Opus 4.5)        │  │
│                       │  Investigation plan, tool sequence,     │  │
│                       │  rule citation, correction template     │  │
│                       └────────────────┬────────────────────────┘  │
│                                        │ Plan                       │
│                       ┌────────────────▼────────────────────────┐  │
│                       │        Executor Agent (Haiku 4.5)       │  │
│                       │  SQL queries, API calls, RAG lookups,   │  │
│                       │  evidence bundle assembly               │  │
│                       └────────────────┬────────────────────────┘  │
│                                        │ Evidence Bundle            │
│                       ┌────────────────▼────────────────────────┐  │
│                       │       Evaluator Agent (Sonnet 4.5)      │  │
│                       │  DSE cross-check, numeric hard block,   │  │
│                       │  confidence score, ready/rework verdict │  │
│                       └────────────────┬────────────────────────┘  │
│                                        │                            │
│                          ┌─────────────▼──────────────┐            │
│                          │       Human Gate            │            │
│                          │  Supervisor / Analyst       │            │
│                          │  Approval → WSP Evidence    │            │
│                          └─────────────┬───────────────┘            │
│                                        │                            │
│                       ┌────────────────▼────────────────────────┐  │
│                       │      Submission Channel Router          │  │
│                       │  CAT Central Repository (FINRA)         │  │
│                       │  ORF / ADF (OTC equity)                 │  │
│                       │  Firm's existing reporting system       │  │
│                       └─────────────────────────────────────────┘  │
│                                                                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐             │
│  │  Rulebook    │  │  WSP Evidence│  │ Audit/Event  │             │
│  │  RAG Corpus  │  │  Vault       │  │ Log Store    │             │
│  └──────────────┘  └──────────────┘  └──────────────┘             │
│                                                                     │
│  ┌────────────────────────────────────────────────────────────┐    │
│  │  Agent Memory Layer: sessions.md + memory.md               │    │
│  └────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────┘
```

---

### 7.2 Deterministic Scoring Engine (DSE)

The DSE is the authoritative numeric and classification engine. The LLM agents never write numeric values into regulatory submissions. Every number destined for a correction is produced and owned by the DSE.

#### 7.2.1 DSE Components

**Schema Validator**
- Validates incoming CAT events against the CAT Technical Specifications (current published version)
- Validates OTC trade reports against FINRA ORF/ADF schema
- Validates listed options events against CAT options schema
- Emits structured rejection objects on schema failure

**Rule-Based Classifier**
- Pattern-matching rules for each of the 20 exception classes
- Deterministic; no probabilistic classification at this layer
- Produces: `{rule_citation, field, expected, actual, severity, event_id, parent_order_id, firm_designated_id, exception_class_id}`

**Numeric Computation Engine**
- Calculates error rates per Rule 6893(c) methodology
- Computes time deltas for deadline miss exceptions (6830, 6622, 6380A/B)
- Validates clock drift measurements against NIST reference timestamps
- Recomputes correction values for DSE-owned fields

**Error Rate Calculator**
- Real-time error rate computation: `(rejected_events / total_submitted_events) * 100`
- Maintains rolling windows: 1-day, 7-day, 30-day
- Emits alert at 4.5% threshold
- Feeds CCO dashboard

#### 7.2.2 DSE Exception Object Schema

```json
{
  "exception_id": "string (UUID)",
  "event_id": "string (CAT event ID)",
  "parent_order_id": "string | null",
  "firm_designated_id": "string (FDID)",
  "exception_class_id": "integer (1-20)",
  "rule_citation": "string (e.g., 'FINRA Rule 6830(a)')",
  "field": "string (CAT field name)",
  "expected": "any (DSE-computed expected value)",
  "actual": "any (submitted value)",
  "severity": "enum: CRITICAL | HIGH | MEDIUM | LOW",
  "authorization_tier": "enum: SUPERVISOR_REQUIRED | PLAYBOOK_ELIGIBLE",
  "venue": "enum: NYSE | NASDAQ | ARCA | AMEX",
  "trading_session": "enum: PRE_OPEN | REGULAR | POST_CLOSE",
  "submission_timestamp": "ISO 8601",
  "feedback_file_id": "string",
  "dse_trace_id": "string (hash of DSE computation log)",
  "created_at": "ISO 8601"
}
```

---

### 7.3 Agent Architecture

FinComply implements a Planner → Executor → Evaluator agent loop. Each role uses a distinct LLM model to prevent self-evaluation bias. All agents are swappable to firm-approved LLMs via a provider abstraction layer.

#### 7.3.1 Provider Abstraction Layer

```python
# Abstract interface — firm swaps concrete implementation
class LLMProvider(Protocol):
    def complete(self, messages: list[Message], tools: list[Tool]) -> Response: ...
    def supports_tool_calling(self) -> bool: ...
    def context_window_tokens(self) -> int: ...

# Default implementations
class ClaudeProvider(LLMProvider): ...      # Anthropic API / on-prem Bedrock
class AzureOpenAIProvider(LLMProvider): ... # Azure OpenAI (firm-approved)
class InternalProvider(LLMProvider): ...    # Firm's internal LLM platform
```

#### 7.3.1a Planner Playbook — Formal Schema

Each exception class has a **Planner Playbook**: a versioned, structured artifact that defines the canonical investigation steps for that exception class. The Planner Agent reads the playbook for the matched exception class and uses it to construct its investigation plan. Playbooks are stored in the FinComply playbook registry and versioned alongside DSE classifiers.

```json
{
  "playbook_id": "string (e.g., 'PLAYBOOK-EC03-v1.2')",
  "exception_class_id": "integer (1–20)",
  "exception_class_name": "string",
  "version": "string (semver)",
  "authorization_tier": "enum: SUPERVISOR_REQUIRED | PLAYBOOK_ELIGIBLE",
  "rule_citations": ["string"],
  "investigation_steps": [
    {
      "step": "integer",
      "description": "string",
      "tool": "string (tool_name:version)",
      "parameters_template": "object (template with DSE exception field references)",
      "expected_output_description": "string",
      "required": "boolean (if false, skip on tool failure)"
    }
  ],
  "correction_template": {
    "fields_to_correct": ["string (CAT field names)"],
    "value_source": "enum: DSE | OMS | EMS | SECURITY_MASTER | MANUAL_SUPERVISOR",
    "pre_correction_checks": ["string (DSE assertions that must pass before correction is staged)"]
  },
  "wsp_evidence_template": {
    "required_fields": ["string"],
    "rule_citations_required": ["string"],
    "supervisor_notes_required": "boolean"
  },
  "effective_from": "ISO 8601 date",
  "corpus_version_required": "string (minimum rulebook RAG version)"
}
```

**Playbook versioning:** Playbook versions are incremented when: (a) the underlying rule is amended and approved through the rule-update governance gate, or (b) Compliance Tech identifies a correction to investigation logic based on operational experience. Version history is retained for audit replay.

#### 7.3.2 Planner Agent (Claude Opus 4.5)

**Responsibility:** Consumes the DSE exception object and produces a structured investigation plan.

**Output schema:**
```json
{
  "plan_id": "string (UUID)",
  "exception_id": "string",
  "investigation_steps": [
    {
      "step": "integer",
      "description": "string",
      "tool": "string (tool name)",
      "parameters": "object",
      "expected_output": "string"
    }
  ],
  "correction_template_id": "string",
  "rule_citations": ["string"],
  "risk_assessment": "string",
  "estimated_confidence": "float (0-1)"
}
```

**Constraints:**
- Must not propose numeric values for any regulated field
- Must cite specific rule text from RAG corpus
- Must identify the correction template applicable to the exception class
- Plan must be deterministically re-executable (no stochastic steps)

#### 7.3.3 Executor Agent (Claude Haiku 4.5)

**Responsibility:** Executes the Planner's investigation plan via tool calls. Returns an evidence bundle.

**Tool catalog:**

| Tool | Description | Data Source |
|---|---|---|
| `query_trade_warehouse` | SQL query on internal blotter, order events, execution records | Databricks SQL |
| `get_cat_feedback_file` | Retrieve specific feedback file record | SFTP-ingested store |
| `get_cat_reporter_portal_error` | Retrieve error detail from CAT Reporter Portal API | CAT Reporter Portal |
| `lookup_security_master` | Security reference data (ticker, CUSIP, instrument type, tick size, lot size) | Internal security master |
| `lookup_mpid` | Market Participant ID lookup | FINRA MPID registry |
| `lookup_lei` | Legal Entity Identifier lookup | GLEIF public API |
| `lookup_fdid` | Firm Designated ID validation | Internal FDID registry |
| `get_clearing_recon_file` | Clearing firm reconciliation records | Internal clearing store |
| `query_rulebook_rag` | Retrieve relevant rule text, FINRA notices, AWC decisions | Rulebook RAG corpus |
| `get_nist_timestamp` | Reference timestamp from NIST Internet Time Service | NIST Time API |
| `get_clock_sync_log` | Clock drift audit records for a device | NIST + internal NTP/PTP logs |
| `get_oms_dropcopy` | OMS drop copy for order event | Internal OMS |
| `get_ems_dropcopy` | EMS drop copy for execution event | Internal EMS |
| `get_surveillance_alert` | Upstream surveillance system alert (optional) | Surveillance system API |
| `get_options_leg_data` | Options complex order leg records | Internal options blotter |
| `get_auction_imbalance` | NYSE/Nasdaq closing auction imbalance records | Venue API |
| `lookup_parent_order` | Parent-child order linkage traversal | Internal order warehouse |
| `get_inter_firm_route` | Inter-firm route linkage records | Internal routing log |

**Tool architectural contracts:**

| Concern | Specification |
|---|---|
| Versioning | Each tool is versioned (`tool_name:v{major}.{minor}`). Executor specifies version in plan; breaking changes require new major version. Old versions retained for replay of historical investigations. |
| Error handling | Tool failure → single automatic retry (exponential backoff, 2s base). On second failure → log `TOOL_FAILED` event to immutable log → Executor returns partial evidence bundle with failure noted → Evaluator downgrades confidence score → triggers NEEDS_REWORK if critical tool failed. |
| Timeout policy | Default: 30s per tool call. Configurable per tool (e.g., `query_trade_warehouse` may need 60s on spike days). Timeout → treated as failure (same retry logic). |
| Authorization | Each tool enforces its own authorization boundary. Executor's service account is scoped to read-only access on all data sources. No tool permits writes to production data stores or submission channels. |
| Audit | Every tool call (input parameters + output + latency + success/failure) is logged to the immutable event log with the parent exception ID and plan ID. This log is included in the WSP evidence audit package. |

**Constraints:**
- May not write any value to a regulated submission
- Must log every tool call and result to the immutable event log
- Must handle tool failures gracefully (retry once, then flag for planner re-plan)

#### 7.3.4 Evaluator Agent (Claude Sonnet 4.5)

**Responsibility:** Validates the Executor's evidence bundle and proposed correction against DSE-recomputed values. The Evaluator is always a separate agent invocation — the Executor never evaluates its own output.

**Evaluation checks:**
1. **Numeric hard block:** Any numeric field in the proposed correction that was not produced by the DSE is automatically rejected. Block rate is logged.
2. **Rule citation accuracy:** Rule citations in the correction match the exception class and field.
3. **Schema compliance:** Proposed correction fields pass DSE schema validator.
4. **Evidence sufficiency:** Evidence bundle contains all required fields per the planner's investigation plan.
5. **Confidence score:** 0.0–1.0. Below 0.7 → "needs-rework" verdict, loops back to Planner.
6. **Enforcement precedent check:** RAG-retrieved AWC decisions cited where applicable.

**Evaluator output:**
```json
{
  "evaluation_id": "string",
  "plan_id": "string",
  "verdict": "enum: READY_FOR_HUMAN | NEEDS_REWORK",
  "confidence_score": "float (0-1)",
  "numeric_block": "boolean",
  "rule_citation_accurate": "boolean",
  "schema_pass": "boolean",
  "evidence_sufficient": "boolean",
  "rework_reason": "string | null",
  "awc_precedents_cited": ["string"],
  "evaluator_trace_hash": "string"
}
```

**Loop behavior:** If `verdict = NEEDS_REWORK`, the exception routes back to the Planner with the Evaluator's rework reason appended. Maximum 3 loops before escalating to supervisor with "Agent Unable to Resolve" flag.

---

### 7.4 Agent Memory System

FinComply implements a persistent memory layer using two structured files that agents read at session start and write at session close. This enables cross-session learning, traceability of past exception patterns, and rulebook update awareness.

#### 7.4.1 sessions.md

Written at the close of each agent session. Contains a structured summary of exceptions processed, decisions made, and tools used in the session.

```markdown
## Session: {session_id} | {ISO 8601 timestamp}
- Exceptions processed: {count}
- Exception classes encountered: {list}
- Notable patterns: {free text — e.g., "High volume of TIF mismatches on ARCA during pre-open session"}
- Tool failures: {count} | {tool names}
- Evaluator blocks: {count}
- Rule updates detected: {rule IDs if any}
- Supervisor overrides: {count} | {exception IDs}
```

#### 7.4.2 memory.md

Consolidated long-term memory. Updated daily by a memory consolidation job that synthesizes sessions.md entries.

```markdown
## Exception Pattern Memory
- {exception_class}: {observed pattern, frequency, venue correlation, time-of-day correlation}

## Rule Update Log
- {rule_id}: {change description} | Detected: {date} | Approved: {date | "pending"}

## Correction Outcome Memory
- {exception_class}: {correction template success rate, common rework reasons}

## Supervisor Override Memory
- {exception_class}: {override frequency, common override reasons — informs future confidence scoring}

## Enforcement Precedent Memory
- {firm name redacted}: {AWC key facts, rule violated, sanction — from public corpus}
```

**Memory access:** Agents read memory.md at session start. Planner uses it to inform investigation plans (e.g., "high ARCA TIF mismatch rate in pre-open → check trading-session code first"). Evaluator uses it to calibrate confidence scoring.

**Privacy:** Memory files contain no individual trader PII, no firm-confidential data, only aggregate patterns and public enforcement information.

---

### 7.5 Rulebook RAG Corpus

#### 7.5.1 Corpus Sources

| Source | Content | Update Frequency |
|---|---|---|
| FINRA.org | Rules 6810–6895 (CAT Compliance Rule, incl. 6820, 6830, 6840, 6893), 6380A, 6380B, 6622, 3110, 5310, 5270, 5320, 6140, 6470; retired OATS rules (7440, 7450) and Rule 4590 tagged historical only | Scheduled crawl: weekly |
| SEC.gov | Rules 611, 612, 613, 15c3-5 | Scheduled crawl: weekly |
| CAT NMS Plan | CAT Technical Specifications, Reporter Portal documentation | Scheduled crawl: monthly |
| FINRA Notices | Regulatory notices (e.g., Notice 17-09 on clock synchronization) | Scheduled crawl: weekly |
| FINRA AWC Decisions | Enforcement actions — Instinet, Citadel, IMC, and others | Scheduled crawl: weekly |
| Venue Specifications | NYSE, Nasdaq, ARCA, AMEX auction and trading rules | Scheduled crawl: monthly |

#### 7.5.2 Rule Update Propagation

FinComply auto-detects rule changes from public sources and proposes updates through a formal approval gate before any change enters the production corpus or DSE classifiers.

**Detection mechanism:**
- Weekly crawl of FINRA.org, SEC.gov, CAT NMS Plan, and FINRA Notices
- Diff algorithm: SHA-256 hash comparison of indexed page sections; on hash change, full text diff extracted
- Change proposal generated: affected rule ID, changed section, old text, new text, affected exception classifiers (if any), proposed corpus diff

**Approval gate flow:**
```
Auto-detection (≤ 24h from publication)
    → FinComply generates structured change proposal
    → Compliance Tech lead receives notification (email + FinComply admin UI)
    → Manual approval gate: Compliance Tech lead approves / rejects / requests modification
         ↳ Approval: corpus updated (new versioned snapshot); old version retained
         ↳ Rejection: proposal archived; re-detected on next crawl if change persists
         ↳ Modification: Compliance Tech edits proposal text; re-approves
    → If DSE classifier logic is affected: separate DSE release process initiated
         (requires Compliance Tech + RRM Supervisor sign-off on classifier change)
    → sessions.md entry logged: "Rule update approved: {rule_id} | corpus_version: {new_version}"
```

**Approval gate is a hard gate.** No rule text enters the production corpus — and no DSE classifier is updated — without explicit Compliance Tech approval. Detection and proposal are automated; approval is always human.

**SLA:** Detection ≤ 24 hours. Compliance Tech approval SLA: 5 business days. DSE classifier update (if required): next release cycle, maximum 30 days after approval.

#### 7.5.3 Corpus Versioning

Each corpus version is timestamped and immutable. Agents always cite the corpus version used for a given investigation (included in WSP evidence record). This ensures that a correction made using one version of Rule 6830 can be reproduced and defended even after the rule is subsequently amended.

---

### 7.6 Clock-Sync Architecture

#### 7.6.1 Hybrid Model

**Real-time stream check (extreme outlier detection):**
- Compares incoming event timestamps against NIST Internet Time Service reference
- Threshold: reject events with timestamp drift > 500ms immediately (configurable)
- Purpose: protect downstream pipeline from wildly inaccurate timestamps
- Latency: < 100ms per event

**T+1 batch check (precise drift analysis):**
- Nightly batch job: compares all event timestamps from the prior trading day against NIST reference
- Filters out network latency noise using statistical smoothing (configurable: p95 or p99 baseline)
- Computes true clock drift at device level
- Threshold: flag drift > 50ms per FINRA Rule 6820
- Produces: device-level clock drift report, WSP evidence record per device if threshold exceeded

#### 7.6.2 NIST Integration

```python
# Reference implementation
GET https://worldtimeapi.org/api/timezone/America/New_York
# Or direct NIST: time.nist.gov (TCP/UDP port 37 or NTP port 123)
```

FinComply owns the clock-sync evidence in WSP records. The clock-sync evidence record includes:
- Device identifier
- Measured timestamp
- NIST reference timestamp at measurement
- Calculated drift (ms)
- Threshold applied
- Pass/fail
- NIST API response hash (integrity verification)

---

### 7.7 Human Gate Workflow State Machine

```
Exception Created (DSE output)
    │
    ├── authorization_tier == PLAYBOOK_ELIGIBLE
    │       │
    │       ▼
    │   Agent Loop (Planner → Executor → Evaluator)
    │       │
    │       ├── verdict == NEEDS_REWORK (max 3 loops)
    │       │       └── Loop back to Planner
    │       │
    │       ├── loops exhausted → "Agent Unable to Resolve" → Analyst Queue (flagged)
    │       │
    │       └── verdict == READY_FOR_HUMAN
    │               │
    │               ▼
    │           Analyst Queue
    │               │
    │               ├── Analyst Approves → WSP Evidence Generated → Submission Channel
    │               ├── Analyst Rejects → Exception Marked Closed / No Correction
    │               └── Analyst Escalates to Supervisor → Supervisor Queue
    │
    └── authorization_tier == SUPERVISOR_REQUIRED
            │
            ▼
        Agent Loop (Planner → Executor → Evaluator)
            │
            └── verdict == READY_FOR_HUMAN
                    │
                    ▼
                Supervisor Queue
                    │
                    ├── Supervisor Approves → WSP Evidence Generated → Submission Channel
                    ├── Supervisor Rejects → Exception Marked Closed / No Correction (WSP record)
                    └── Supervisor Overrides Agent Correction → Manual Correction Entry
                            → DSE validates override numeric values
                            → WSP Evidence Generated (override flagged)
                            → Submission Channel
```

**State definitions:**

| State | Description |
|---|---|
| `INGESTED` | Exception object created by DSE from feedback file |
| `PLANNING` | Planner Agent generating investigation plan |
| `EXECUTING` | Executor Agent running tool calls |
| `EVALUATING` | Evaluator Agent assessing evidence bundle |
| `REWORK` | Evaluator returned NEEDS_REWORK; looping |
| `AGENT_FAILED` | Max loops exhausted; human must investigate |
| `ANALYST_QUEUE` | Awaiting analyst review |
| `SUPERVISOR_QUEUE` | Awaiting supervisor sign-off |
| `APPROVED` | Human approved; routing to submission channel |
| `REJECTED` | Human rejected; exception closed with WSP record |
| `SUBMITTED` | Correction submitted to CAT/ORF/ADF |
| `CONFIRMED` | CAT/ORF/ADF confirmed acceptance of correction |
| `RESUBMIT_FAILED` | Submission channel returned error; alert raised |
| `CLOSED` | Exception fully resolved |

---

### 7.8 Feedback File Ingestion Pipeline

```
FINRA SFTP Server
    │
    ▼ (scheduled pull: every 30 minutes during market hours; hourly off-hours)
SFTP Ingestion Service
    │ (validates file integrity: hash check, schema check)
    ▼
Raw File Store (immutable; 90-day retention)
    │
    ▼
Parser & Normalizer
    │ (converts FINRA feedback file format → internal event schema)
    ▼
DSE Intake Queue (backpressure-enabled; Kafka or equivalent)
    │
    ▼
DSE Batch Processor
    │ (classifies exceptions; applies schema validator; computes error rates)
    ▼
Exception Store (Databricks)
    │
    ├── Agent Job Queue (exceptions dispatched to Planner)
    └── Error Rate Calculator (feeds CCO dashboard)
```

**Resilience:** If FINRA SFTP is unavailable or feedback file is delayed:
- Ingestion service retries on exponential backoff
- System continues operating on previously ingested exceptions
- Alert raised to RRM supervisor after 2-hour gap in expected file delivery
- No data loss; all ingested files are immutable in raw store

---

### 7.9 Resubmission Channel

FinComply never submits directly to CAT or OTC reporting channels. The resubmission flow is:

**CAT corrections:**
1. Human approves correction in Human Gate
2. FinComply generates correction payload (all numeric values DSE-sourced)
3. Payload staged in Correction Queue with WSP evidence record hash
4. Firm's existing CAT reporting pipeline picks up correction payload
5. Firm's pipeline submits to CAT Central Repository
6. CAT acceptance/rejection response returned → FinComply updates exception state
7. On rejection: exception re-enters pipeline as a new exception with rejection context

**OTC equity corrections (ORF/ADF — Rules 6622, 6380A/B):**
1. Human approves correction
2. FinComply labels original exception + suggested correction as a structured `OTCCorrectionPackage`:
   ```json
   {
     "exception_id": "string",
     "original_report": { /* fields as submitted */ },
     "suggested_correction": { /* DSE-computed corrected fields */ },
     "rule_citation": "string",
     "correction_rationale": "string (agent narrative)",
     "wsp_evidence_id": "string",
     "routing_channel": "enum: ORF | ADF",
     "requires_human_submission": true
   }
   ```
3. `OTCCorrectionPackage` is written to the firm's OTC reporting system integration point (configurable: REST webhook, file drop, message queue)
4. Firm's OTC reporting system displays the labeled package to the human operator
5. Human operator triggers final submission from the firm's reporting system
6. Firm's reporting system returns submission result (accepted / rejected) to FinComply via callback
7. FinComply updates exception state (`SUBMITTED` or `RESUBMIT_FAILED`)

**FINRA Rule 6470 (clearly erroneous transactions):**
1. DSE flags potential clearly-erroneous event
2. Agent loop produces investigation summary with Rule 6470 criteria analysis
3. Supervisor (always required for 6470) reviews and approves
4. FinComply generates FINRA Rule 6470 correction request package
5. Routes to firm's existing reporting system for supervisor-triggered submission

---

### 7.10 WSP Evidence System

#### 7.10.1 WSP Evidence Schema (FinComply Default)

```json
{
  "wsp_record_id": "string (UUID)",
  "exception_id": "string",
  "rule_cited": "string (e.g., 'FINRA Rule 6830(a); Rule 3110')",
  "exception_class_id": "integer",
  "exception_class_name": "string",
  "reviewer_id": "string (anonymized employee ID)",
  "reviewer_role": "enum: ANALYST | SUPERVISOR",
  "review_timestamp": "ISO 8601",
  "disposition": "enum: APPROVED | REJECTED | OVERRIDE",
  "sample_definition": "string (description of exception population)",
  "agent_trace_hash": "string (SHA-256 of full agent trace log)",
  "dse_trace_hash": "string (SHA-256 of DSE computation log)",
  "evaluator_confidence_score": "float",
  "correction_payload_hash": "string (SHA-256 of correction payload)",
  "submission_timestamp": "ISO 8601 | null",
  "submission_channel": "enum: CAT | ORF | ADF | FIRM_SYSTEM",
  "submission_result": "enum: ACCEPTED | REJECTED | PENDING | null",
  "corpus_version": "string (rulebook RAG version at decision time)",
  "override_notes": "string | null",
  "created_at": "ISO 8601",
  "hash_chain_prev": "string (SHA-256 of prior WSP record — chain integrity)"
}
```

#### 7.10.2 WSP Output Formats

- **JSON/Parquet:** Primary format for audit repository, querying, and analytics
- **PDF:** Generated on demand for regulatory submission, FINRA examiner review, and internal audit packages. Rendered from JSON using a firm-configurable template (FinComply default template provided; firms may substitute)

#### 7.10.3 Cryptographic Hash Chain

Each WSP record includes the hash of the prior record (`hash_chain_prev`), forming a tamper-evident chain. Any modification to a historical record breaks the chain, detectable by the audit module. Immutability is enforced at the storage layer (append-only store).

#### 7.10.4 Retention

- WSP evidence records: 7 years (SEC Rule 17a-4)
- Raw FINRA feedback files: 90 days (configurable; extend to 7 years for full compliance)
- Agent trace logs and DSE computation logs: 7 years
- sessions.md and memory.md: 7 years

---

### 7.11 Integration Layer

FinComply operates as a **standalone system** with optional integration.

#### 7.11.1 Upstream Integration (optional)

If a firm has an existing surveillance or compliance system (Actimize, SMARTS, Alteryx, internal), FinComply can ingest its alerts and signals as supplementary evidence in the Executor Agent's tool catalog.

```python
# Generic upstream connector interface
class UpstreamConnector(Protocol):
    def get_alert(self, event_id: str) -> Alert | None: ...
    def get_signals(self, date_range: DateRange) -> list[Signal]: ...
```

If no upstream system exists, FinComply operates on raw Databricks trade warehouse data directly.

#### 7.11.2 Downstream Integration (optional)

FinComply emits classified exceptions and events downstream via:
- **Webhook:** POST to configured endpoint on exception state change
- **Event stream:** Kafka topic (configurable)
- **Direct output:** Structured JSON files to firm's internal data lake if no downstream consumer

```json
{
  "event_type": "EXCEPTION_CLASSIFIED | CORRECTION_APPROVED | CORRECTION_SUBMITTED | EXCEPTION_CLOSED",
  "exception_id": "string",
  "exception_class_id": "integer",
  "rule_cited": "string",
  "severity": "string",
  "state": "string",
  "timestamp": "ISO 8601"
}
```

---

## 8. 20 Exception Classifiers

Each exception classifier specifies: rule citation, DSE detection logic, authorization tier, planner playbook summary, correction template, and WSP evidence template.

---

### Exception 1 — Late Reporting Past 8:00 AM ET T+1 Deadline

**Rule:** FINRA Rule 6830(a)  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- Compare `event_timestamp` in CAT submission to `8:00 AM ET` on `submission_date + 1 trading day`
- Flag if `submission_timestamp > T+1 08:00:00 ET`
- Account for market holiday calendar (NYSE trading calendar)

**Planner Playbook:**
1. Retrieve order event from trade warehouse by `event_id`
2. Retrieve OMS drop copy timestamp
3. Identify delay root cause: OMS processing lag, SFTP failure, upstream system delay
4. Cite Rule 6830(a) and applicable Rapid Remediation guidance

**Correction Template:** Resubmit event with corrected timestamps; include late-filing explanation in CAT Reporter Portal comments field (if applicable)

**WSP Evidence Template:** Rule 6830(a); disposition; root cause of delay; corrective action taken; supervisory review (analyst under playbook)

---

### Exception 2 — Time-in-Force Code Mismatch

**Rule:** FINRA Rule 6830  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** CRITICAL  

**DSE Detection Logic:**
- Compare `timeInForce` field in CAT submission against OMS/EMS drop copy TIF value
- Flag known mismatches: GTX submitted as IOC, DAY submitted as GTC, etc.
- Cross-reference with `order_type` and `trading_session` for contextual validation

**Planner Playbook:**
1. Retrieve OMS drop copy for order
2. Retrieve EMS drop copy (if routed externally)
3. Identify: OMS-to-CAT mapping error, system configuration error, or manual override
4. Pull AWC precedents (Instinet, IMC patterns from memory.md/RAG)
5. Cite Rule 6830 TIF field specification

**Correction Template:** Submit corrected `timeInForce` value per OMS source-of-truth; document mapping correction

**WSP Evidence Template:** Supervisor ID; rule citation; original vs. corrected TIF value; root cause (mapping error / system config); AWC precedent cited; corrective action; sign-off timestamp

---

### Exception 3 — Leaves Quantity ≠ 0 on Fully Canceled Orders

**Rule:** FINRA Rule 6830  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** CRITICAL  

**DSE Detection Logic:**
- For events with `orderStatus = CANCELED` or `cancelType` populated:
  - Assert `leavesQty = 0`
  - Flag if `leavesQty > 0`
- Cross-check cumulative fill quantity: `filledQty + leavesQty ≤ originalQty`

**Planner Playbook:**
1. Retrieve full order lifecycle from trade warehouse (new → partial fills → cancel)
2. Compute cumulative fill quantity from execution records
3. Verify cancel event timestamp vs. last execution timestamp
4. Identify: premature cancel event, fill event out of sequence, or system calculation error
5. Pull AWC precedent (Citadel pattern from memory.md/RAG)

**Correction Template:** Resubmit cancel event with `leavesQty = 0`; if fills were misequenced, correct order lifecycle sequence

**WSP Evidence Template:** Supervisor sign-off; order lifecycle audit trail; DSE-computed correct leavesQty; Citadel AWC precedent citation

---

### Exception 4 — Clock Synchronization Drift > 50ms from NIST

**Rule:** FINRA Rule 6820  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** HIGH  

**DSE Detection Logic:**
- Real-time check: drift > 500ms → reject event at ingestion
- T+1 batch: compute true drift per device; flag if drift > 50ms (after latency smoothing)
- NIST reference: `time.nist.gov`

**Planner Playbook:**
1. Retrieve NIST timestamp at event measurement time
2. Retrieve device clock-sync audit record
3. Identify affected device(s) and event population
4. Cross-reference with NTP/PTP infrastructure logs (if available from firm)
5. Cite Rule 6820 50ms threshold

**Correction Template:** Resubmit events with corrected timestamps per NIST reference; document device remediation action

**WSP Evidence Template:** Supervisor sign-off; device identifier; measured drift; NIST reference hash; affected event count; infrastructure remediation plan

---

### Exception 5 — Parent-Child Order Linkage Break

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- For each child order event, assert `parentOrderID` resolves to a valid parent order in the CAT repository
- Flag if parent order not found, or parent event timestamp is after child event timestamp

**Planner Playbook:**
1. Traverse order hierarchy in trade warehouse: parent → child(ren)
2. Identify missing parent event or incorrect parent ID mapping
3. Check OMS routing log for parent order origination
4. Cite Rule 6830 order linkage field specification

**Correction Template:** Resubmit child event with correct `parentOrderID`; or submit missing parent event first, then resubmit child

**WSP Evidence Template:** Order hierarchy diagram; correct parent-child IDs; root cause (ID mapping error / missing parent submission)

---

### Exception 6 — Route Event Without Matching Execution or Cancel

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** MEDIUM  

**DSE Detection Logic:**
- For each route event, assert a matching execution event or cancel event exists with the same `routeID`
- Flag orphan route events with no downstream resolution within reporting window

**Planner Playbook:**
1. Retrieve route event from trade warehouse
2. Query downstream execution and cancel events by `routeID`
3. Check inter-firm route linkage records (tool: `get_inter_firm_route`)
4. Identify: execution event missing from CAT, cancel event not submitted, or ID mismatch

**Correction Template:** Submit missing execution or cancel event; or correct `routeID` mapping

---

### Exception 7 — Missing or Invalid Firm Designated ID (FDID)

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- Assert `firmDesignatedID` (FDID) is populated and resolves to a valid FDID in the firm's FDID registry
- Flag: null FDID, expired FDID, FDID assigned to wrong account type

**Planner Playbook:**
1. Look up FDID in internal FDID registry (tool: `lookup_fdid`)
2. Cross-reference account in trade warehouse
3. Identify: new account not yet registered, FDID mapping table error, account type mismatch

**Correction Template:** Populate correct FDID; if FDID not registered, initiate FDID registration (separate workflow)

---

### Exception 8 — Trading Session Code Error

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** MEDIUM  

**DSE Detection Logic:**
- Compare `tradingSession` field against event timestamp
- Pre-Open session: 4:00 AM – 9:29:59 AM ET
- Regular session: 9:30:00 AM – 4:00:00 PM ET
- Post-Close session: 4:00:01 PM – 8:00:00 PM ET
- Flag mismatches between timestamp and `tradingSession` code

**Planner Playbook:**
1. Extract event timestamp from trade warehouse
2. Compute correct trading session from timestamp
3. Identify: static session code hardcoded in OMS configuration, DST transition error (see corner cases)

**Correction Template:** Resubmit with correct `tradingSession` code

---

### Exception 9 — Department-Type Mismatch

**Rule:** FINRA Rule 6830; FINRA Rule 5310  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** CRITICAL  

**DSE Detection Logic:**
- Compare `departmentType` (agency / principal / riskless principal) against internal order classification in trade warehouse
- Riskless principal requires two-leg reporting; agency does not
- Flag if `departmentType` does not match internal trade classification

**Planner Playbook:**
1. Retrieve trade classification from internal blotter (agency vs. principal)
2. If riskless principal: verify two-leg structure (Exception 19 classifier)
3. Identify: OMS misconfiguration, trader manual entry error, new product type not mapped

**Correction Template:** Resubmit with correct `departmentType`; if riskless principal, verify two-leg structure before resubmission

**WSP Evidence Template:** Supervisor sign-off; internal trade classification evidence; rule 5310 best execution interaction (if applicable)

---

### Exception 10 — Customer Handling Instructions Missing / Invalid

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** MEDIUM  

**DSE Detection Logic:**
- Assert `customerHandlingInstruction` is populated where required (customer orders)
- Valid values: held, not-held, and enumerated CAT CHI codes
- Flag: null CHI on customer order, invalid CHI code, CHI inconsistent with `orderType`

**Planner Playbook:**
1. Retrieve order from trade warehouse; check customer vs. proprietary classification
2. Look up applicable CHI codes for order type in CAT Technical Specifications (RAG)
3. Identify: OMS mapping gap for new order type, customer instruction not captured

**Correction Template:** Resubmit with correct CHI code

---

### Exception 11 — Manual Order Flag Error

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** LOW  

**DSE Detection Logic:**
- Cross-reference `manualOrderIndicator` against OMS order entry method
- Flag: electronic order flagged as manual, or manual order not flagged

**Planner Playbook:**
1. Retrieve OMS entry method from trade warehouse
2. Identify: OMS configuration error or new order entry workflow not mapped

**Correction Template:** Resubmit with correct `manualOrderIndicator`

---

### Exception 12 — Representative Order Handling Misclassification

**Rule:** FINRA Rule 6140  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** HIGH  

**DSE Detection Logic:**
- For orders with `representativeOrderIndicator = true`:
  - Assert required fields for representative orders are populated
  - Assert classification is consistent with Rule 6140 criteria
- Flag: incorrect representative order designation

**Planner Playbook:**
1. Retrieve full order context from trade warehouse
2. Cite Rule 6140 representative order criteria from RAG
3. Identify: broker classification error, new order type not mapped to 6140

**Correction Template:** Resubmit with corrected `representativeOrderIndicator` and supporting fields; supervisor must confirm rule 6140 applicability

**WSP Evidence Template:** Supervisor sign-off; Rule 6140 citation; order classification evidence

---

### Exception 13 — Price / Quantity Out of Bounds vs. Security Master

**Rule:** FINRA Rule 6830; SEC Rule 15c3-5  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** CRITICAL  

**DSE Detection Logic:**
- Look up security in internal security master: tick size, lot size, price bands, price limits
- Flag: price not a valid tick increment, quantity not a valid lot size, price outside circuit breaker bands
- Cross-reference with Rule 15c3-5 pre-trade risk control data where available

**Planner Playbook:**
1. Look up security master record (tool: `lookup_security_master`)
2. Verify tick size, lot size, price band at time of event
3. Check for corporate action effective on trade date (stock split, ticker change)
4. Cite Rule 6830 + Rule 15c3-5

**Correction Template:** Supervisor must validate correct price/quantity before any resubmission; DSE computes corrected values

**WSP Evidence Template:** Supervisor sign-off; security master data at time of event; corporate action check; Rule 15c3-5 cite

---

### Exception 14 — Display Flag Error on Non-Displayed Orders

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** MEDIUM  

**DSE Detection Logic:**
- For orders with `displayIndicator = false` (non-displayed):
  - Assert `displayPrice` and `displayQty` are null or zero
  - Flag inconsistency between display indicator and display fields

**Planner Playbook:**
1. Retrieve order from trade warehouse; check order type (iceberg, hidden, reserve)
2. Identify: OMS display field mapping error for non-displayed order types

**Correction Template:** Resubmit with corrected display fields

---

### Exception 15 — Options Complex Order Leg-Linkage Error

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  
**Scope:** Listed equity options, single-leg and multi-leg only (OTC/exotic: v2)  

**DSE Detection Logic:**
- For multi-leg options orders:
  - Assert all legs reference a common `complexOrderID`
  - Assert leg sequence numbers are contiguous and non-duplicate
  - Assert leg execution quantities sum to complex order quantity
  - Assert underlying security IDs are valid per security master
- Flag: missing leg, duplicate leg, quantity mismatch, invalid complex order link

**Planner Playbook:**
1. Retrieve all legs of complex order from options blotter (tool: `get_options_leg_data`)
2. Verify leg linkage structure per CAT Technical Specifications (RAG)
3. Compute leg quantity sum vs. complex order quantity
4. Identify: leg event not submitted, leg ID mismatch, quantity calculation error

**Correction Template:** Resubmit missing or corrected leg events with correct `complexOrderID`

---

### Exception 16 — Closing Auction Event-Type Mis-tagging

**Rule:** FINRA Rule 6830; NYSE / Nasdaq venue specifications  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- For MOC (Market on Close), LOC (Limit on Close), IO (Imbalance Offset), Nasdaq Closing Cross orders:
  - Assert `orderType` and `orderEventType` match venue closing auction specifications
  - Assert timing is consistent with auction order acceptance windows
  - NYSE MOC/LOC: must be received by 3:45 PM ET (regular cutoff), 3:58 PM ET (imbalance-offset eligible)
  - Nasdaq Closing Cross: must be received by 3:50 PM ET
- Flag: wrong `orderType`, wrong `orderEventType`, timestamp outside acceptance window

**Planner Playbook:**
1. Retrieve order from trade warehouse; check venue and order type
2. Look up venue-specific closing auction rules (tool: `get_auction_imbalance`, RAG)
3. Identify: incorrect order type mapping, late order mis-tagged as on-close, imbalance-offset order mis-tagged

**Correction Template:** Resubmit with corrected `orderType` and `orderEventType`

---

### Exception 17 — OTC Trade-Reporting Deadline Miss (> 10 Seconds to ORF)

**Rule:** FINRA Rule 6622; Rule 6380B  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- For OTC equity trades reported to ORF:
  - Compute delta: `orf_report_timestamp - trade_execution_timestamp`
  - Flag if delta > 10 seconds (FINRA Rule 6622 T+10s requirement)
- Account for market hours vs. extended hours different reporting windows

**Planner Playbook:**
1. Retrieve execution record from trade warehouse
2. Retrieve ORF report timestamp from OTC reporting system
3. Compute reporting latency; identify root cause of delay
4. Cite Rule 6622 and applicable FINRA guidance on late reporting

**Correction Template:** FinComply labels exception + suggested correction; routes to firm's OTC reporting system; human triggers submission

---

### Exception 18 — Nasdaq/ADF Trade-Reporting Deadline Miss

**Rule:** FINRA Rule 6380A  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- For trades reported to ADF:
  - Compute reporting latency per Rule 6380A requirements
  - Flag violations of applicable time limits
- Note: Rule 6380A has stricter requirements for certain trade types; DSE applies correct rule variant

**Planner Playbook:**
1. Same structure as Exception 17 but for ADF channel
2. Cite Rule 6380A and applicable exemptions (if any)

**Correction Template:** Label + suggest correction; route to firm's ADF reporting system

---

### Exception 19 — Riskless Principal Two-Leg Reporting Error

**Rule:** FINRA Rule 6380; Rule 5310  
**Authorization tier:** SUPERVISOR REQUIRED  
**Severity:** CRITICAL  

**DSE Detection Logic:**
- For trades classified as riskless principal:
  - Assert two legs are reported: Leg 1 (firm buys from market), Leg 2 (firm sells to customer)
  - Assert Leg 1 and Leg 2 quantities match
  - Assert Leg 1 and Leg 2 prices are correctly reported
  - Assert timing: Leg 1 must precede Leg 2 in time
  - Assert correct `capacity` and `departmentType` on each leg

**Planner Playbook:**
1. Retrieve both legs from trade warehouse
2. Verify quantity and price symmetry
3. Verify timing sequence
4. Cross-reference with Rule 5310 best execution obligations (riskless principal context)
5. Cite Rule 6380 two-leg reporting requirements from RAG

**Correction Template:** Resubmit corrected leg(s); supervisor must confirm both legs before resubmission

**WSP Evidence Template:** Supervisor sign-off; both leg records; quantity/price symmetry verification; Rule 5310 best execution cite

---

### Exception 20 — Inter-Firm Route Linkage Mismatch

**Rule:** FINRA Rule 6830  
**Authorization tier:** Playbook-eligible  
**Severity:** HIGH  

**DSE Detection Logic:**
- For orders routed to external firms:
  - Assert the routed-to firm's CAT events for the same order reconcile with the routing firm's events
  - Assert `routeID` on routing firm's route event matches `routeID` on receiving firm's new order event
  - Assert quantities and timestamps are consistent across firms

**Planner Playbook:**
1. Retrieve routing event from trade warehouse
2. Query inter-firm route linkage records (tool: `get_inter_firm_route`)
3. Identify: ID mismatch, receiving firm event not yet submitted (timing), quantity discrepancy
4. Note: cross-firm reconciliation requires FINRA CAT to mediate if receiving firm disagrees

**Correction Template:** Resubmit routing firm's route event with corrected `routeID`; if receiving firm's events are the source of mismatch, flag for receiving-firm coordination (cannot unilaterally correct)

---

## 9. UI Specifications

### 9.1 Exception Queue

**Primary view for RRM analysts and supervisors.**

**Layout:** Filterable, sortable data table with the following columns:
- Exception ID
- Exception Class (name + rule citation)
- Severity (color-coded: red=CRITICAL, orange=HIGH, yellow=MEDIUM, blue=LOW)
- Authorization Tier (Supervisor Required / Playbook)
- Current State (badge: Ingested / Planning / Agent Queue / Analyst Queue / Supervisor Queue / etc.)
- Exception Age (time since ingested; color shifts as Rapid Remediation window approaches)
- Venue
- Assigned To

**Filters:** Exception class, severity, authorization tier, state, venue, date range, trading session  
**Quick actions:** Assign, escalate, open detail view

**Keyboard shortcuts (required — analysts triage high volumes under time pressure):**

| Key | Action |
|---|---|
| `j` / `k` | Move down / up in queue |
| `a` | Approve (playbook-eligible only) |
| `r` | Reject |
| `e` | Escalate to supervisor |
| `Enter` | Open exception detail |
| `Escape` | Return to queue |
| `/` | Focus search/filter |
| `b` | Bulk-select toggle |

**Bulk approval workflow (required for spike-day volumes):**

At 1% error rate on 2M events, analysts face up to 20,000 exceptions per day. Single-click-per-exception is not a viable workflow. The queue must support:

1. **Bulk select:** Checkbox column; "Select all playbook-eligible" shortcut selects all `ANALYST_QUEUE` exceptions not yet reviewed.
2. **Bulk review summary:** Before bulk approve, show a grouped summary: exception class → count → top DSE-computed correction per class. Analyst confirms each class group, not each individual exception.
3. **Bulk approve:** Approve all selected. WSP evidence generated per-exception automatically. Audit log records bulk action with analyst ID, timestamp, and exception count.
4. **Partial bulk:** Analyst can exclude specific exceptions from a bulk action (e.g., flag outliers for individual review).

**Empty states (all must be designed, not blank screens):**

| State | What the user sees |
|---|---|
| No exceptions in queue | "All caught up. No exceptions pending review." + last-processed timestamp + link to error rate dashboard |
| AGENT_FAILED exceptions | Warning banner: "N exceptions require manual triage — agent could not produce a correction. Review each directly." + filtered view of failed exceptions with DSE raw output |
| First login (no data yet) | Onboarding card: "Waiting for first FINRA feedback file. Expected: [next scheduled SFTP pull time]." + link to system status |

---

### 9.2 Exception Detail View

**Agent Investigation Trace Panel:**
- Collapsible sections: DSE exception object → Planner plan → Executor tool calls (each call + result) → Evaluator assessment
- Rule text cited (expandable, from RAG corpus with corpus version)
- AWC enforcement precedents cited (expandable)
- **Evaluator verdict badge:** GREEN (all checks passed), YELLOW (passed with flagged ambiguity — reason shown inline), RED (blocked — specific blocking reason, e.g. "DSE numeric mismatch on field leaveQty")
- "Agent Unable to Resolve" flag (if max loops exhausted) — routes to manual triage with raw DSE output visible

**Proposed Correction Panel:**
- Side-by-side view: submitted value vs. proposed corrected value
- All numeric fields labeled: "Computed by DSE — not editable by agent"
- Human-editable fields (notes, override justification) clearly separated
- Approve / Reject / Escalate / Override buttons

**Order-Event Lineage:**
- Timeline visualization: parent order → child orders → route events → executions → cancel
- Each event timestamped; flagged events highlighted
- Cross-firm route events shown as dashed line (awaiting counterparty reconciliation)

---

### 9.3 WSP Evidence Pane

- View/download WSP evidence record in JSON and PDF
- Hash chain integrity status (green checkmark / red warning)
- Linked agent trace hash and DSE trace hash (clickable — opens raw log)
- Export audit package (selected records → ZIP with JSON + PDF)

---

### 9.4 Supervisor Approval Flow

- Dedicated Supervisor Queue tab; badged with count of pending items
- Exception detail view with prominent Approve / Reject / Override CTA
- Override flow: requires written justification; DSE validates any manually entered numeric values before WSP record is generated
- Approval → confirmation modal with summary of action → WSP evidence record generated immediately

---

### 9.5 CCO Dashboard

**Error Rate Panel:**
- Rolling error rate gauge (configurable window: 7-day, 30-day, 90-day)
- Threshold lines: 1% (steady-state target), 3% (spike-day target), 4.5% (alert threshold), 5% (regulatory ceiling)
- Color zones: green / yellow / orange / red

**Calendar Heatmap:**
- Daily error rate displayed as heatmap calendar (month view)
- Color coding: green ≤1%, yellow 1–3%, orange 3–4.5%, red >4.5%
- Click day → drilldown to exception breakdown for that day

**Exception Volume Chart:**
- Line chart: daily exception volume vs. rolling average
- Spike days highlighted

**Top Exception Classes:**
- Bar chart: exception volume by class, current period vs. prior period

**Quarterly CCO Risk Report:**
- Auto-generated; CCO reviews, annotates, and certifies within FinComply
- Archived with cryptographic hash on certification

---

### 9.6 Rule-Citation Chat (Read-Only)

**Available to:** All FinComply users (analysts, supervisors, CCO, auditors)  
**Scope:** Rulebook RAG queries only; no access to correction workflow  

**Behavior:**
- Natural language query: "What is the FINRA Rule 6830 deadline for reporting a route event?"
- Agent retrieves from RAG corpus and cites: rule text, section, corpus version, AWC precedents if relevant
- All answers include a rule-text citation and corpus version stamp

---

### 9.7 FINRA Examiner Read-Only Audit Pane

- Separate login flow (firm-provisioned, time-limited credentials)
- Full exception search: date range, rule, event ID, FDID
- View: exception detail, agent trace, WSP evidence, DSE computation log
- Export: selected records in FINRA-standard format
- No write access; no access to correction workflow or pending queue

---

## 10. Corner Cases

### 10.1 Clock Drift Spanning Daylight Saving Time Transition

**Scenario:** Event timestamps near the DST transition (2:00 AM ET second Sunday in March / first Sunday in November) may be ambiguous or incorrectly converted.

**Handling:**
- DSE uses IANA timezone database (`America/New_York`) with UTC-normalized internal timestamps
- NIST comparison performed in UTC; conversion to ET applied only for display
- Events within ±2 hours of DST transition are flagged for additional clock-drift review
- WSP evidence record notes DST transition proximity

---

### 10.2 Cross-Venue Parent-Child Linkage

**Scenario:** Parent order originates on NYSE; child order routes to NASDAQ for execution. Both venues have separate CAT submissions; `parentOrderID` linkage must span venues.

**Handling:**
- Executor queries both venue blotter records
- Inter-firm route linkage tool resolves cross-venue parent-child linkage using `routeID`
- If linkage cannot be resolved programmatically, exception escalates to analyst with "Cross-Venue Linkage — Manual Review Required" flag

---

### 10.3 Riskless Principal Two-Leg Timing

**Scenario:** Leg 1 (firm buys) and Leg 2 (firm sells to customer) are submitted in reverse chronological order in the feedback file due to system batch ordering.

**Handling:**
- DSE orders legs by `executionTimestamp`, not by feedback file sequence
- Timing validation performed on `executionTimestamp` field, not on file arrival order
- If `executionTimestamp` on Leg 2 precedes Leg 1: flagged as potential sequence error, supervisor review required

---

### 10.4 Fractional Shares

**Scenario:** Execution of fractional share quantities (e.g., 0.5 shares) may not conform to standard lot size validation.

**Handling:**
- Security master includes `fractionalShareEligible` flag
- DSE exempts fractional-share-eligible securities from standard lot size bounds check
- Fractional quantity reported per CAT Technical Specifications fractional share guidance

---

### 10.5 Odd Lots

**Scenario:** Odd lot executions (< 100 shares for most equity securities) have different reporting requirements and may not trigger price improvement obligations.

**Handling:**
- DSE applies odd lot flag based on security master round lot size
- Exception 13 (price/quantity bounds) exempts valid odd lot quantities
- Best execution (Rule 5310) cite in Exception 9/19 notes odd lot exemption where applicable

---

### 10.6 Auction Imbalance-Offset Orders Mid-Auction

**Scenario:** NYSE imbalance-offset (IO) orders must be submitted within a specific window after the MOC/LOC cutoff; late IO orders submitted after 3:58 PM ET are not eligible.

**Handling:**
- Exception 16 DSE checks IO order timestamps against NYSE IO acceptance window (3:45–3:58 PM ET)
- Late IO orders flagged separately from other closing auction errors
- Venue spec RAG provides current NYSE IO window; subject to rule-update monitoring

---

### 10.7 Corporate Actions Mid-Order

**Scenario:** Stock split, reverse split, or ticker change occurs while an order is live (multi-day GTC order). Post-corporate action prices and quantities require adjustment.

**Handling:**
- Security master lookup (tool: `lookup_security_master`) includes effective date of corporate actions
- DSE applies pre/post corporate action multiplier when validating price/quantity fields
- Exception 13 correction template includes corporate action adjustment documentation
- Supervisor review required (Exception 13 is SUPERVISOR REQUIRED)

---

### 10.8 MPID Changes Mid-Quarter

**Scenario:** A firm changes its Market Participant ID (MPID) during a reporting quarter. Historical CAT events reference the old MPID; new events reference the new MPID.

**Handling:**
- MPID lookup tool (`lookup_mpid`) maintains historical MPID-to-firm mapping with effective date ranges
- DSE validates MPID against the effective MPID as of `eventTimestamp`, not current MPID
- Transition window events flagged for manual review; Compliance Tech updates MPID mapping table

---

### 10.9 CAT Feedback File Delays

**Scenario:** FINRA SFTP delivers feedback file late (e.g., infrastructure issue on FINRA side). Rapid Remediation window is measured from when the error was reportable, not from when FinComply received the file.

**Handling:**
- FinComply ingestion service records SFTP file delivery timestamp
- Rapid Remediation window is computed from the FINRA-published feedback file timestamp (inside the file), not from FinComply's receipt time
- Alert raised to RRM supervisor after 2-hour gap in expected file delivery
- No data loss; file processed immediately upon receipt regardless of delay

---

### 10.10 Downstream Resubmission Failures

**Scenario:** Approved correction is submitted to CAT/ORF/ADF but the receiving system returns an error.

**Handling:**
- Exception state moves to `RESUBMIT_FAILED`
- Alert raised to RRM analyst and supervisor
- System displays the receiving system's error code and description
- Analyst reviews: if the error indicates a schema issue, the correction cycles back through DSE for revalidation
- WSP evidence record updated with submission failure event and resolution

---

### 10.11 Rapid Remediation Window Breach

**Scenario:** Exception is not corrected within FINRA's Rapid Remediation window (typically T+2 or T+3 depending on error type).

**Handling:**
- DSE tracks Rapid Remediation window deadline per exception class
- Alert escalates: analyst → supervisor → CCO as deadline approaches (T-24h, T-4h, T-0)
- After breach: exception flagged as "Rapid Remediation Window Breached"; WSP evidence records the breach with timeline
- CCO notified immediately
- Compliance counsel workflow may be triggered (out of FinComply scope; alert emitted to downstream)

---

### 10.12 Error Rate Spike Lockout

**Scenario:** Error rate spikes above 4.5% internal threshold. DSE alerts; if rate continues to 5% (regulatory ceiling), FinComply must not mask the situation.

**Handling:**
- At 4.5%: CCO dashboard alert (orange); email/SMS notification to RRM supervisor and CCO
- At 5%: CCO dashboard alert (red); escalation notification; FinComply continues processing (does not halt) — halting would make the situation worse
- FinComply generates an auto-drafted CCO risk memo: current error rate, top contributing exception classes, recent volume trend, suggested remediation priority order
- Human decides whether to engage FINRA proactively (out of FinComply scope)

---

### 10.13 Agent vs. DSE Disagreement

**Scenario:** Planner or Executor agent proposes a correction that differs from DSE's recomputed values for a numeric field.

**Handling:**
- Evaluator performs hard block on any LLM-proposed numeric value that differs from DSE output
- Exception moves to `NEEDS_REWORK` state with "DSE-Agent Numeric Disagreement" flag
- If disagreement persists after 3 loops: escalated to supervisor with both DSE value and agent's narrative explanation
- Supervisor decides; DSE value is the default; supervisor override requires written justification
- All disagreements logged to immutable event log for pattern analysis

---

### 10.14 Supervisor Override Audit

**Scenario:** Supervisor overrides the agent's proposed correction with a manually entered value.

**Handling:**
- DSE validates supervisor's manually entered numeric values before WSP record is generated
- If DSE rejects the supervisor's value (schema violation, bounds error): supervisor is blocked; must correct entry
- If DSE accepts the supervisor's value: WSP record generated with "SUPERVISOR_OVERRIDE" flag, written justification required, override tagged in immutable event log
- Override patterns tracked in memory.md for future Planner calibration

---

### 10.15 LLM Vendor Outage

**Scenario:** The configured LLM provider (Anthropic API, Azure OpenAI, internal LLM) becomes unavailable.

**Handling:**
- DSE continues operating independently (DSE has no LLM dependency)
- Agent loop enters degraded mode: exceptions are classified and queued by DSE; agent investigation is paused
- Exception queue shows "Agent Unavailable — Awaiting Recovery" state for affected exceptions
- Analysts can proceed with manual investigation using the DSE exception object and order-event lineage view (tool calls still executable manually from the UI in degraded mode)
- System attempts provider reconnection on exponential backoff
- If firm has configured a fallback LLM provider, automatic failover occurs within 60 seconds

---

### 10.16 Zombie Exceptions (Repeated Correction Failures)

**Scenario:** An exception fails correction 3+ times — each attempted correction generates a new feedback file error from FINRA.

**Handling:**
- After 2 failed corrections: exception flagged as "Persistent Exception — Compliance Counsel Review Recommended"
- Planner receives full correction history as context (from sessions.md / memory.md and the exception event log)
- Third attempt: supervisor override required; analyst alone cannot approve
- After 3 failed corrections: CCO notified; exception escalated to "Zombie" status
- Zombie exception management is surfaced in CCO dashboard as a separate widget
- FinComply generates a "Zombie Exception Briefing" document: full timeline, all attempted corrections, FINRA responses, agent disagreement flags

---

## 11. Non-Functional Requirements

### 11.1 Performance

| Requirement | Specification |
|---|---|
| Exception triage p95 latency | < 60 seconds (feedback ingest → correction queued for human) |
| Exception triage p50 latency | < 20 seconds |
| Feedback file ingestion throughput | ≥ 10M events/hour |
| Spike day processing | Must sustain 3–8M events/day without degradation |
| Agent loop max duration | 3 minutes per exception (timeout → AGENT_FAILED state) |
| CCO dashboard refresh rate | Near real-time (< 30-second lag) |
| WSP evidence PDF generation | < 10 seconds |

### 11.2 Scalability

- Horizontal scaling: all stateless components (DSE, agent runners, ingestion) scale horizontally
- Exception queue: distributed queue (Kafka or equivalent) with backpressure
- Databricks SQL: existing firm Databricks cluster; FinComply connection pool configured per firm sizing
- Storage: partitioned by date and exception class; supports 7-year retention without degradation

### 11.3 Availability

| Requirement | Specification |
|---|---|
| Availability (market hours: 6 AM – 8 PM ET) | 99.9% |
| Availability (off-hours) | 99.5% |
| RTO | < 15 minutes |
| RPO | < 5 minutes |
| Planned maintenance window | Weekends 2 AM – 6 AM ET (subject to firm approval) |

### 11.4 Data Security (NFR)

| Requirement | Specification |
|---|---|
| Data in transit | TLS 1.3 minimum on all internal and external connections |
| Data at rest | AES-256 encryption on all persistent storage |
| WSP evidence integrity | SHA-256 cryptographic hash chain (tamper-evident) |
| Agent memory files | Encrypted at rest; access restricted to fincomply-memory service |
| Databricks connectivity | Encrypted connection; credentials via secret store (Vault or OCI Vault) |
| FINRA SFTP | SFTP with key-based authentication; host fingerprint verified |
| NIST API | HTTPS only; response integrity verified (NIST API response hash stored in clock-sync evidence) |

### 11.5 Disaster Recovery

| Requirement | Specification |
|---|---|
| Recovery time objective (RTO) | < 15 minutes |
| Recovery point objective (RPO) | < 5 minutes |
| Backup frequency | Exception store: continuous (Databricks Delta Lake ACID); WSP vault: hourly snapshot |
| Multi-zone deployment | Minimum two availability zones for all stateful components |
| Failover | Automatic failover for queue (Kafka replication factor ≥ 3); manual failover for LLM provider (configurable) |
| Chaos testing | Quarterly failure injection tests; results reviewed by Compliance Tech lead |

### 11.6 Observability

- Structured logging: all components emit JSON-structured logs
- Metrics: Prometheus-compatible metrics endpoint (error rates, agent latency, tool call success rate, evaluator block rate)
- Distributed tracing: OpenTelemetry trace IDs propagated through DSE → Planner → Executor → Evaluator chain
- Alerts: PagerDuty or equivalent integration for: error rate ≥ 4.5%, resubmission failure, LLM vendor outage, feedback file delay > 2 hours, hash chain integrity failure

---

## 12. Security & Compliance

### 12.1 Data Residency

- All CAT and trade data: US-only storage and processing
- No data egress to public LLM APIs without firm's explicit data-residency agreement in place
- Default configuration: all LLM inference on-prem or in firm-approved private cloud

### 12.2 Authentication & Authorization

- Identity: firm's existing SSO/SAML provider
- Role-based access control (RBAC):
  - `analyst`: exception queue, playbook approvals, read-only audit pane
  - `senior_analyst`: analyst + escalation authority
  - `supervisor`: supervisor queue, all exception approvals, monthly WSP rollup
  - `cco`: CCO dashboard, quarterly report certification, read-only all
  - `auditor`: read-only all (no queue access)
  - `examiner`: read-only audit pane only (time-limited, firm-provisioned)
  - `admin`: system configuration, rulebook RAG management, user provisioning
- Entitlement layer: all data access scoped to role + business-unit assignment

### 12.3 Data Encryption

- In transit: TLS 1.3 minimum
- At rest: AES-256
- WSP evidence hash chain: SHA-256

### 12.4 Regulatory Compliance

| Requirement | Implementation |
|---|---|
| SEC Rule 17a-4 (7-year retention) | Append-only immutable store; hash chain integrity checks |
| FINRA Rule 3110 (supervision) | Auto-generated WSP evidence for every human gate decision |
| FINRA Rule 6820 (clock sync) | NIST API integration; hybrid real-time + T+1 batch |
| Data minimization | FinComply does not store PII beyond what is necessary for exception resolution |
| Audit log tamper detection | Cryptographic hash chain on WSP evidence; alerts on chain break |

### 12.5 LLM Security

- Prompt injection mitigation: all LLM inputs are structured JSON (not free-form text from external sources); RAG retrieval results are sanitized before inclusion in prompts
- Model output validation: Evaluator agent + DSE cross-check prevents hallucinated values from reaching submission channels
- No LLM model training on firm data without explicit firm consent
- sessions.md and memory.md: contain no PII, no firm-confidential numeric data, only aggregate patterns

---

## 13. Infrastructure & Deployment

### 13.1 Deployment Options

| Option | Description | Demo Target |
|---|---|---|
| On-premises | All components run within firm's data center | Yes (primary) |
| Private cloud | All components in firm's private cloud environment | Yes (secondary) |
| Public cloud (private VPC) | Firm-managed VPC with data-residency controls | Optional |

**Reference demo deployment:** Oracle Cloud Infrastructure (OCI)

### 13.2 Containerization

FinComply is packaged as a set of Docker containers, orchestrated via Kubernetes. The following examples are provided; firms may adapt to their infrastructure standards.

**Reference implementations:**

| Option | Use Case |
|---|---|
| **Kubernetes (Helm chart)** | Production; horizontal scaling; recommended for firms with existing K8s infrastructure |
| **Docker Compose** | Development, testing, small-firm deployment |
| **OCI Container Engine for Kubernetes (OKE)** | Reference demo on Oracle Cloud |
| **AWS EKS** | Firms on AWS with Bedrock LLM |
| **Azure AKS** | Firms on Azure with Azure OpenAI |

**Core services (containers):**

| Service | Description |
|---|---|
| `fincomply-ingestion` | SFTP pull, file validation, DSE intake queue producer |
| `fincomply-dse` | Deterministic Scoring Engine: schema validator, classifier, error rate calculator |
| `fincomply-planner` | Planner Agent runner (Opus 4.5) |
| `fincomply-executor` | Executor Agent runner (Haiku 4.5) with tool call dispatcher |
| `fincomply-evaluator` | Evaluator Agent runner (Sonnet 4.5) |
| `fincomply-human-gate` | Workflow state machine, Human Gate UI backend |
| `fincomply-wsp` | WSP evidence generation, hash chain management |
| `fincomply-rag` | Rulebook RAG corpus server, rule-update crawler |
| `fincomply-memory` | sessions.md + memory.md read/write service |
| `fincomply-api` | REST API gateway (internal + examiner pane) |
| `fincomply-ui` | React frontend (exception queue, dashboards, audit pane) |
| `fincomply-clock` | Clock-sync service (NIST API, hybrid real-time + T+1 batch) |
| `fincomply-integration` | Optional: upstream/downstream integration connector |

### 13.3 Data Infrastructure

| Component | Technology |
|---|---|
| Exception store | Databricks Delta Lake (existing firm infrastructure) |
| Agent job queue | Apache Kafka (or OCI Streaming on demo) |
| WSP evidence store | Append-only object storage (OCI Object Storage / S3 / Azure Blob) |
| Raw feedback file store | Object storage (90-day → 7-year configurable) |
| Rulebook RAG vector store | PostgreSQL + pgvector (or Pinecone as alternative) |
| sessions.md / memory.md | Git-managed filesystem (append-only branch per session) |
| Audit event log | Apache Iceberg table (immutable, 7-year partition) |

---

## 14. Budget & ROI

### 14.1 Year-1 MVP Build Cost

| Category | Estimate |
|---|---|
| Engineering FTE (8–12, fully loaded) | $3.2M – $4.8M |
| Cloud / compute (demo + dev/test) | $200K – $500K |
| LLM API compute (Anthropic / on-prem allocation) | $100K – $300K |
| CAT compliance specialist consulting | $200K – $400K |
| QA, security audit, penetration testing | $200K – $400K |
| **Total Year-1** | **$4.0M – $6.4M** |

### 14.2 Year-2+ Steady-State

| Category | Estimate |
|---|---|
| Ops, on-call, SRE | $500K – $800K |
| LLM model maintenance + rule updates | $200K – $400K |
| Compliance monitoring, FINRA rule tracking | $200K – $300K |
| Feature development (v2 scope) | $1.0M – $1.5M |
| **Total Year-2** | **$1.9M – $3.0M** |

### 14.3 3-Year TCO

| Year | Low | High |
|---|---|---|
| Year 1 | $4.0M | $6.4M |
| Year 2 | $1.9M | $3.0M |
| Year 3 | $1.5M | $2.5M |
| **3-Year TCO** | **$7.4M** | **$11.9M** |

### 14.4 ROI Model

| Benefit | Low | High |
|---|---|---|
| Fine avoidance (per avoided FINRA enforcement action) | $1.0M | $3.8M |
| RRM FTE efficiency (40–60% reduction in manual exception hours) | $800K/yr | $2.0M/yr |
| External counsel reduction during FINRA exams | $200K/yr | $600K/yr |
| Rapid Remediation compliance improvement (reduced late-filing exposure) | $300K/yr | $1.0M/yr |
| **Year-1 ROI payback** | Single enforcement action avoidance recoups 19–175% of Year-1 build cost |

---

## 15. Governance & Ownership

### 15.1 Ownership Structure

| Role | Responsibility |
|---|---|
| **Primary Owner:** Compliance Technology | Day-to-day platform ownership, engineering delivery, on-call |
| **Build Partner:** Markets Technology | Trade warehouse integration, OMS/EMS drop copy, Databricks |
| **Main Stakeholder:** Compliance Business (CCO / RRM) | Business requirements, exception classifier validation, WSP approval |

### 15.2 Governance Committee

The following governance model is prescribed as best practice. Firms should adapt to their internal governance structure.

The governance committee has **three voting members** (Compliance Technology, Markets Technology, Internal Audit) and one veto authority (CCO Office). Decisions require simple majority of the three voting members, subject to CCO veto within 5 business days of any vote.

| Role | Voting Rights | Veto Rights |
|---|---|---|
| Compliance Technology lead | **Yes (1 of 3 votes)** | No |
| Markets Technology lead | **Yes (1 of 3 votes)** | No |
| Internal Audit representative | **Yes (1 of 3 votes)** | No |
| CCO Office representative | No (non-voting) | **Yes** (on scope changes; 5-business-day window) |
| RRM Supervisor | Advisory only | No |

**Governance cadences:**
- Monthly: exception classifier performance review; rule update approvals
- Quarterly: CCO risk report review; v-next scope review; budget review
- Annual: architecture review; security audit; 17a-4 retention audit

### 15.3 Rule Update Governance SLA

| Stage | Responsible | SLA |
|---|---|---|
| Public source change detected | FinComply (automated) | ≤ 24 hours |
| Compliance Tech review | Compliance Technology | ≤ 5 business days |
| DSE classifier update (if logic changes) | Compliance Tech + Markets Tech | ≤ 30 days from approval |
| Corpus version deployed | Compliance Technology | ≤ 5 days from approval |

### 15.4 Change Control

- All DSE classifier changes require: Compliance Technology review + RRM Supervisor sign-off
- All LLM model upgrades require: security review + Compliance Technology approval
- All scope changes require: Governance Committee vote + CCO veto period (5 business days)

---

## 16. Roadmap & Milestones

### v1 (MVP) — Months 1–12

| Milestone | Month | Deliverable |
|---|---|---|
| Architecture finalized | M1 | DSE spec, agent architecture, data model |
| Databricks integration | M2 | Trade warehouse read connector operational |
| SFTP ingestion + DSE MVP | M3 | Feedback file ingestion + 10 exception classifiers |
| All 20 exception classifiers | M5 | DSE complete; unit tests ≥ 99% precision |
| Planner + Executor agents | M7 | Agent loop operational; tool catalog complete |
| Evaluator agent + numeric hard block | M8 | Evaluator operational; zero hallucination verified |
| Human Gate UI | M9 | Exception queue, approval workflow, WSP generation |
| CCO Dashboard | M10 | Rolling error rate, calendar heatmap, alerting |
| Rulebook RAG corpus | M10 | FINRA + SEC rules + AWC decisions indexed |
| Memory system | M11 | sessions.md + memory.md read/write operational |
| Security audit + pen test | M11 | External security review complete |
| UAT with RRM team | M11–M12 | User acceptance testing; exception recall ≥ 95% verified |
| **MVP GA** | **M12** | **Full MVP in production** |

### v2 — Months 13–24

| Feature | Month |
|---|---|
| Trader self-service chat (Teams-embedded) | M14 |
| CAIS integration | M16 |
| Blue Sheets / EBS | M18 |
| Large Trader Reporting (13h-1) | M20 |
| 15c3-5 pre-trade monitoring | M22 |
| OTC options + index options (single-leg) | M24 |

### v3 — Months 25–36

| Feature | Month |
|---|---|
| Reg SHO locate/close-out recordkeeping | M28 |
| Exotic structured product options | M30 |
| Index options multi-leg | M32 |
| Public API + multi-entity orchestration | M34 |
| Advanced fine-tuning pipeline | M36 |

---

## 17. Appendices

### Appendix A — Regulatory Reference Index

| Rule | Description | FinComply Coverage |
|---|---|---|
| FINRA Rule 6830 | CAT reporting — order events | MVP: all 20 exception classes |
| FINRA Rule 6893(c) | CAT maximum error rate | MVP: error rate calculator + alerting |
| FINRA Rule 6870 | CAT data correction and resubmission | MVP: resubmission channel |
| FINRA Rule 6820 | Clock synchronization requirements | MVP: NIST hybrid clock sync |
| FINRA Rule 6380A | Nasdaq/ADF trade reporting | MVP: exception #18 |
| FINRA Rule 6380B | ORF trade reporting | MVP: exception #17 |
| FINRA Rule 6622 | OTC equity trade reporting | MVP: exception #17 |
| FINRA Rule 6470 | Clearly erroneous transactions | MVP |
| FINRA Rule 7440/7450 | Order audit trail (OATS successor via CAT) | MVP: order event lineage |
| FINRA Rule 3110 | Supervision / WSP requirements | MVP: WSP evidence system |
| FINRA Rule 5310 | Best execution | MVP: exception #9, #19 cite |
| FINRA Rule 5270/5320 | Trading ahead / front-running | MVP: rule text in RAG |
| FINRA Rule 6140 | Other trading practices | MVP: exception #12 |
| SEC Rule 611 | Order protection (trade-through) | MVP: RAG only |
| SEC Rule 612 | Sub-penny pricing | MVP: DSE price validation |
| SEC Rule 613 | CAT NMS Plan | MVP: CAT Technical Specifications |
| SEC Rule 15c3-5 | Market access / pre-trade controls | MVP: exception #13 cite; v2: pre-trade monitoring |
| SEC Rule 13h-1 | Large Trader Reporting | v2 |
| Reg SHO | Short sale requirements | v3 |

---

### Appendix B — Proposed Additional Scope (v2 / v3)

**CAIS (Customer and Account Information System) — v2**

CAIS requires broker-dealers to submit customer account information to CAT on a separate submission cadence (T+1 for new accounts). CAIS exceptions include missing account records, invalid account type codes, and stale account data. FinComply v2 will add a CAIS exception classifier set and a dedicated CAIS submission channel router. Rationale for v2: CAIS has its own schema, submission cycle, and API endpoint separate from CAT event reporting. Adding it to MVP would increase scope without improving the core exception triage loop.

**Blue Sheets / Electronic Blue Sheets (EBS) — v2**

Blue Sheets are produced in response to SEC/FINRA examination requests, not as a continuous reporting obligation. FinComply v2 will add a Blue Sheet request workflow: ingest SEC/FINRA request → query trade warehouse → assemble Blue Sheet → supervisor review → submit. Rationale for v2: request-driven workflow; low daily volume but high-stakes; requires a different workflow model than the continuous exception triage loop.

**Large Trader Reporting — SEC Rule 13h-1 — v2**

Rule 13h-1 requires large traders to file Form 13H and maintain an LTID for use in EBS requests. FinComply v2 will add LTID tracking, Form 13H amendment monitoring, and EBS response assembly for large trader requests. Rationale for v2: separate regulatory regime from CAT; LTID tracking requires a new data entity not present in MVP.

**15c3-5 Pre-Trade Risk Controls — v2**

Rule 15c3-5 requires brokers to implement pre-trade risk controls. FinComply v2 will add a 15c3-5 monitoring module: alert when order-level or aggregate risk limits are exceeded, flag potential market access violations for supervisor review. This is a monitoring function, not an enforcement function — FinComply does not block orders. Rationale for v2: pre-trade is a different control plane from post-trade CAT reconciliation; requires integration with OMS risk systems not in MVP scope.

**Reg SHO Locate / Close-Out Recordkeeping — v3**

Reg SHO requires broker-dealers to maintain daily locate logs and manage close-out obligations for fail-to-deliver positions. FinComply v3 will add a Reg SHO recordkeeping module: daily locate log management, close-out obligation detection, threshold securities monitoring. Rationale for v3: operationally distinct from CAT; requires clearing and settlement data integration not in MVP or v2 scope.

---

### Appendix C — Enforcement Precedent Summary (AWC)

*The following are public FINRA AWC decisions used as precedent context in the FinComply Rulebook RAG corpus. Cited in Evaluator Agent risk-scoring.*

| Matter | Rule Violated | Key Finding | Sanction |
|---|---|---|---|
| Instinet LLC (2023) | FINRA Rule 6830 | Systematic TIF code misreporting (GTX vs IOC); Rule 3110 supervisory gap; manual correction process unable to keep pace with volume | $3.8M |
| Citadel Securities (2024) | FINRA Rule 6830 | Leaves-quantity ≠ 0 on fully canceled orders (31.2B events); 33 total error types; inadequate post-submission reconciliation | $1.0M |
| IMC Financial Markets (2024) | FINRA Rule 6830 | TIF code "GTX" vs. "IOC" at volume (~7.5B events); no WSPs for CAT reporting | $1.2M |

*Note: AWC citations are from public FINRA records. FinComply's Rulebook RAG corpus indexes these decisions as precedent for enforcement risk context. The corpus is updated weekly from FINRA public enforcement records.*

---

*FinComply PRD v1.0 — End of Document*

*This document is a public reference architecture. It does not contain confidential information belonging to any firm. Firms deploying FinComply should review all regulatory citations against current published rules and obtain their own legal and compliance review before production deployment.*
