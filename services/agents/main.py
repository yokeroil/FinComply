import sys
sys.path.insert(0, "/app")

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional
from shared.database import get_db
from shared.config import get_settings
from planner import run_planner
from executor import run_executor
from evaluator import run_evaluator

app = FastAPI(title="FinComply Agents", version="1.0.0")


@app.get("/health")
async def health():
    settings = get_settings()
    return {
        "status": "ok",
        "service": "fincomply-agents",
        "api_key_set": bool(settings.anthropic_api_key),
    }


class PlanRequest(BaseModel):
    exception_id: str
    loop_iteration: int = 1
    rework_reason: Optional[str] = None


class ExecuteRequest(BaseModel):
    exception_id: str
    plan_id: str
    plan: dict
    loop_iteration: int = 1


class EvaluateRequest(BaseModel):
    exception_id: str
    execution_id: str
    plan: dict
    evidence_bundle: dict
    loop_iteration: int = 1


@app.post("/plan")
async def plan_endpoint(req: PlanRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    if not settings.anthropic_api_key or settings.anthropic_api_key.startswith("sk-ant-api03-YOUR"):
        raise HTTPException(503, "ANTHROPIC_API_KEY not configured. Add it to your .env file.")
    try:
        result = await run_planner(req.exception_id, req.loop_iteration, req.rework_reason, db)
        await db.commit()
        return result
    except Exception as e:
        await db.rollback()
        raise HTTPException(500, str(e))


@app.post("/execute")
async def execute_endpoint(req: ExecuteRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    if not settings.anthropic_api_key or settings.anthropic_api_key.startswith("sk-ant-api03-YOUR"):
        raise HTTPException(503, "ANTHROPIC_API_KEY not configured. Add it to your .env file.")
    try:
        result = await run_executor(req.exception_id, req.plan_id, req.plan, req.loop_iteration, db)
        await db.commit()
        return result
    except Exception as e:
        await db.rollback()
        raise HTTPException(500, str(e))


@app.post("/evaluate")
async def evaluate_endpoint(req: EvaluateRequest, db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    if not settings.anthropic_api_key or settings.anthropic_api_key.startswith("sk-ant-api03-YOUR"):
        raise HTTPException(503, "ANTHROPIC_API_KEY not configured. Add it to your .env file.")
    try:
        result = await run_evaluator(
            req.exception_id, req.execution_id, req.plan,
            req.evidence_bundle, req.loop_iteration, db
        )
        await db.commit()
        return result
    except Exception as e:
        await db.rollback()
        raise HTTPException(500, str(e))
