# FinComply — CAT Compliance AI Agent

Public, firm-agnostic AI-powered CAT (Consolidated Audit Trail) compliance agent for investment banks.

## Quick Start

### 1. Add your Anthropic API key

```bash
cp .env.example .env
# Edit .env and set: ANTHROPIC_API_KEY=sk-ant-api03-...
```

> The API key is only required for the agent loop (Planner → Executor → Evaluator).  
> The UI, DSE, and dashboard all work without it using pre-seeded demo data.

### 2. Start everything

```bash
docker compose up --build
```

First build takes ~3–5 minutes. Subsequent starts are much faster.

### 3. Open the app

| Service | URL |
|---------|-----|
| UI (landing) | http://localhost:3000 |
| Dashboard | http://localhost:3000/app |
| API docs | http://localhost:8000/docs |
| Agents API | http://localhost:8001/docs |
| MinIO console | http://localhost:9001 (minioadmin / minioadmin) |

### 4. Demo login credentials

| Username | Role | Access |
|----------|------|--------|
| `analyst1` | Analyst | Analyst queue approval |
| `supervisor1` | Supervisor | Full approval + override |
| `cco1` | CCO | Dashboard + read-only |
| `admin` | Admin | All access |

Password: anything (local dev mode)

---

## Architecture

```
SFTP (mock) → ingestion → Redis stream → DSE (20 classifiers)
                                              ↓
                                    exceptions table
                                              ↓
                                       orchestrator
                                     ↙     ↓      ↘
                                Planner  Executor  Evaluator
                                (Opus)   (Haiku)   (Sonnet)
                                              ↓
                                    ANALYST_QUEUE / SUPERVISOR_QUEUE
                                              ↓
                                      Human Gate (UI)
                                              ↓
                                    WSP Evidence (hash chain)
```

## Services

| Service | Port | Description |
|---------|------|-------------|
| `api` | 8000 | FastAPI gateway (auth, exceptions, dashboard, WSP) |
| `agents` | 8001 | Planner/Executor/Evaluator (Anthropic API) |
| `dse` | — | Deterministic Scoring Engine (20 classifiers) |
| `orchestrator` | — | Agent loop coordinator |
| `ingestion` | — | SFTP poller + feedback file parser |
| `ui` | 3000 | React + TypeScript frontend |
| `postgres` | 5432 | PostgreSQL 16 + pgvector |
| `redis` | 6379 | Redis 7 (streams + pub/sub) |
| `minio` | 9000 | S3-compatible object storage |
| `mock-sftp` | 2222 | Mock FINRA SFTP server |

## Exception Classes

| ID | Name | Rule | Auth Tier |
|----|------|------|-----------|
| EC-001 | Late Report | FINRA Rule 6830 | Playbook Eligible |
| EC-002 | TIF Mismatch | FINRA Rule 6830 | **Supervisor Required** |
| EC-003 | Price Outside NBBO | SEC Rule 611 | **Supervisor Required** |
| EC-004 | Quantity Mismatch | FINRA Rule 6830 | **Supervisor Required** |
| EC-005 | Symbol Error | FINRA Rule 6830 | Playbook Eligible |
| EC-006 | Side Mismatch | FINRA Rule 6830 | Playbook Eligible |
| EC-007 | Account Type Error | FINRA Rule 6830 | Playbook Eligible |
| EC-008 | Capacity Mismatch | FINRA Rule 6830 | Playbook Eligible |
| EC-009 | Exchange MIC Error | FINRA Rule 6830 | **Supervisor Required** |
| EC-010 | Option Leg Missing | FINRA Rule 6830 | Playbook Eligible |
| EC-011 | Multi-Leg Linkage Broken | FINRA Rule 6830 | Playbook Eligible |
| EC-012 | Trade Through Violation | SEC Rule 611 | **Supervisor Required** |
| EC-013 | Short Sale Locate Missing | Reg SHO 203(b) | **Supervisor Required** |
| EC-014 | Large Trader ID Missing | SEC Rule 13h-1 | Playbook Eligible |
| EC-015 | Duplicate Submission | FINRA Rule 6830 | Playbook Eligible |
| EC-016 | Cancel Without Original | FINRA Rule 6830 | Playbook Eligible |
| EC-017 | Sequence Gap | FINRA Rule 6830 | Playbook Eligible |
| EC-018 | Routing Mismatch | FINRA Rule 6830 | Playbook Eligible |
| EC-019 | Clock Drift Detected | FINRA Rule 4590 | **Supervisor Required** |
| EC-020 | Missing Required Field | FINRA Rule 6830 | Playbook Eligible |

## Environment Variables

See `.env.example` for all available variables. Only `ANTHROPIC_API_KEY` is required.

## Stopping

```bash
docker compose down          # stop containers
docker compose down -v       # stop + delete volumes (wipes DB)
```
