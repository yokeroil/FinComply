# FinComply — CAT Compliance AI Agent

Public, firm-agnostic AI-powered CAT (Consolidated Audit Trail) compliance agent for investment banks.

## Prerequisites

- **Docker Desktop** — [download](https://www.docker.com/products/docker-desktop/)
- **On Windows:** run all commands in **PowerShell** or Windows Terminal, not Git Bash. Docker Desktop on Windows does not add Docker to the Git Bash PATH.
- Git and a text editor to set your `.env` file.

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

Aligned with PRD §8. All classes are CAT-reporting exceptions (FINRA Rules 6800-series). Adjacent surveillance checks (Reg NMS Rule 611, Reg SHO) live in a separate v2/v3 scope.

| ID | Name | Rule | Auth Tier |
|----|------|------|-----------|
| EC-001 | Late Reporting Past T+1 08:00 ET | FINRA Rule 6830(a) | Playbook Eligible |
| EC-002 | Time-in-Force Code Mismatch | FINRA Rule 6830 | **Supervisor Required** |
| EC-003 | Leaves Quantity ≠ 0 on Canceled Orders | FINRA Rule 6830 | **Supervisor Required** |
| EC-004 | Clock Synchronization Drift > 50ms | FINRA Rule 6820 | **Supervisor Required** |
| EC-005 | Parent-Child Order Linkage Break | FINRA Rule 6830 | Playbook Eligible |
| EC-006 | Route Event Without Matching Execution/Cancel | FINRA Rule 6830 | Playbook Eligible |
| EC-007 | Missing or Invalid FDID | FINRA Rule 6830 | **Supervisor Required** |
| EC-008 | Trading Session Code Error | FINRA Rule 6830 | Playbook Eligible |
| EC-009 | Department-Type Mismatch | FINRA Rule 6830 | **Supervisor Required** |
| EC-010 | Customer Handling Instructions Missing/Invalid | FINRA Rule 6830 | Playbook Eligible |
| EC-011 | Manual Order Flag Error | FINRA Rule 6830 | Playbook Eligible |
| EC-012 | Representative Order Handling Misclassification | FINRA Rule 6830 | **Supervisor Required** |
| EC-013 | Price/Quantity Out of Bounds vs. Security Master | FINRA Rule 6830 | **Supervisor Required** |
| EC-014 | Display Flag Error on Non-Displayed Orders | FINRA Rule 6830 | Playbook Eligible |
| EC-015 | Options Complex Order Leg-Linkage Error | FINRA Rule 6830 | Playbook Eligible |
| EC-016 | Closing Auction Event-Type Mis-tagging | FINRA Rule 6830 | Playbook Eligible |
| EC-017 | OTC Trade-Reporting Deadline Miss (>10s to ORF) | FINRA Rule 6622 | Playbook Eligible |
| EC-018 | Nasdaq/ADF Trade-Reporting Deadline Miss | FINRA Rule 6380A/6380B | Playbook Eligible |
| EC-019 | Riskless Principal Two-Leg Reporting Error | FINRA Rule 6830 | **Supervisor Required** |
| EC-020 | Inter-Firm Route Linkage Mismatch | FINRA Rule 6830 | Playbook Eligible |

## Environment Variables

See `.env.example` for all available variables. Only `ANTHROPIC_API_KEY` is required.

### Demo mode (no API key required)

Set `DEMO_MODE=true` in your `.env` to replay a pre-recorded EC-019 Clock Drift agent trace — full Planner reasoning, Executor correction draft, and GREEN Evaluator verdict — without making any Anthropic API calls. The agent loop UI runs completely from this canned trace.

```bash
# In .env
DEMO_MODE=true
```

---

## Using the API

Two FastAPI services expose HTTP endpoints:

| Service | URL | Purpose |
|---------|-----|---------|
| Main API | `http://localhost:8000/docs` | Exception queue, approvals, WSP, dashboard, auth |
| Agents API | `http://localhost:8001/docs` | Agent loop trigger/status (internal — called by orchestrator) |

**Authenticate (all main API routes are RBAC-gated):**

```bash
# Get a JWT token
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "supervisor1", "password": "any"}'

# Use the token
curl http://localhost:8000/api/exceptions \
  -H "Authorization: Bearer <token>"
```

The agents API (`localhost:8001`) is called by the orchestrator internally. Do not call it directly from user-facing code.

---

## Adding a new exception class

**5-step guide** for adding EC-021 or any new exception type.

**Step 1** — Create the classifier file:

```python
# services/dse/classifiers/ec021_my_new_rule.py
from .registry import classifier, ClassifierResult, ClassificationContext

@classifier(class_id=21)
def classify_my_new_rule(event: dict, ctx: ClassificationContext) -> ClassifierResult | None:
    # Return ClassifierResult if the exception applies, None otherwise.
    # ctx.oms_snapshot, ctx.nbbo_snapshot, ctx.security_master_symbols are available.
    ...
```

**Step 2** — Register it in `services/dse/classifiers/__init__.py`:

```python
from . import (
    ...,
    ec021_my_new_rule,   # add this line
)
```

If you skip this step, the classifier silently never runs.

**Step 3** — If your new class requires supervisor sign-off before correction, add its ID to `services/shared/shared/constants.py`:

```python
SUPERVISOR_REQUIRED_CLASSES: frozenset[int] = frozenset({2, 3, 4, 9, 12, 13, 19, 21})
```

This single constant controls queue routing in both the DSE and the orchestrator. Do not add it anywhere else.

**Step 4** — Test your classifier without Docker:

```bash
# From repo root
pytest services/dse/tests/
```

Or add a test case to `services/dse/tests/test_classifiers.py` following the existing patterns.

**Step 5** — Apply changes:

```bash
docker compose restart dse   # if using docker-compose.override.yml (volume-mounted)
docker compose up --build    # if using the default setup
```

---

## Development workflow (faster iteration)

A `docker-compose.override.yml` is included for local development. It mounts source directories into containers and enables `uvicorn --reload` for the API and agents services, so changes to Python files take effect without a full rebuild.

```bash
docker compose up            # auto-loads docker-compose.override.yml
```

For the DSE (a plain asyncio process, not uvicorn), restart the service after classifier changes:

```bash
docker compose restart dse
```

**Windows note:** Volume mounts for paths under OneDrive (`C:\Users\...\OneDrive\...`) may fail silently with Docker Desktop in WSL2 mode. If hot reload is not working, move the repo to a local path (e.g. `C:\Projects\FinComply`) or use `docker compose up --build` instead.

---

## Stopping

```bash
docker compose down          # stop containers
docker compose down -v       # stop + delete volumes (wipes DB)
```

---

## Production deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for the production checklist: real SFTP, OMS integration, secrets management, Kubernetes HPA, and Kafka migration path.
