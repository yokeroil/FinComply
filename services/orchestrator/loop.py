import asyncio
import logging
import uuid
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
import httpx

from shared.models import ExceptionRecord
from shared.config import get_settings

log = logging.getLogger("orchestrator")

SUPERVISOR_REQUIRED = {2, 3, 4, 9, 12, 13, 19}


async def run_agent_loop(exception_id: str, db: AsyncSession) -> None:
    settings = get_settings()
    max_loops = settings.max_agent_loops
    timeout = settings.agent_loop_timeout_seconds
    agents_url = settings.agents_url

    exc = (await db.execute(
        select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id))
    )).scalar_one_or_none()
    if not exc:
        log.error("Exception %s not found", exception_id)
        return

    rework_reason = None
    plan = None
    plan_id = None

    async with httpx.AsyncClient(timeout=timeout) as client:
        for loop_n in range(1, max_loops + 1):
            log.info("Loop %d/%d for exception %s", loop_n, max_loops, exception_id)

            # ── Planning ──────────────────────────────────────────────────────
            await _set_state(db, exc.id, "PLANNING")
            try:
                r = await client.post(f"{agents_url}/plan", json={
                    "exception_id": exception_id,
                    "loop_iteration": loop_n,
                    "rework_reason": rework_reason,
                })
                r.raise_for_status()
                plan_data = r.json()
                plan = plan_data["plan"]
                plan_id = plan_data["plan_id"]
            except Exception as e:
                log.error("Planner failed: %s", e)
                await _set_state(db, exc.id, "AGENT_FAILED")
                await db.commit()
                return

            # ── Execution ─────────────────────────────────────────────────────
            await _set_state(db, exc.id, "EXECUTING")
            try:
                r = await client.post(f"{agents_url}/execute", json={
                    "exception_id": exception_id,
                    "plan_id": plan_id,
                    "plan": plan,
                    "loop_iteration": loop_n,
                })
                r.raise_for_status()
                exec_data = r.json()
                execution_id = exec_data["execution_id"]
                evidence_bundle = exec_data["evidence_bundle"]
            except Exception as e:
                log.error("Executor failed: %s", e)
                await _set_state(db, exc.id, "AGENT_FAILED")
                await db.commit()
                return

            # ── Evaluation ────────────────────────────────────────────────────
            await _set_state(db, exc.id, "EVALUATING")
            try:
                r = await client.post(f"{agents_url}/evaluate", json={
                    "exception_id": exception_id,
                    "execution_id": execution_id,
                    "plan": plan,
                    "evidence_bundle": evidence_bundle,
                    "loop_iteration": loop_n,
                })
                r.raise_for_status()
                eval_data = r.json()
                verdict = eval_data["verdict"]
                rework_reason = eval_data.get("rework_reason")
            except Exception as e:
                log.error("Evaluator failed: %s", e)
                await _set_state(db, exc.id, "AGENT_FAILED")
                await db.commit()
                return

            # ── Route on verdict ──────────────────────────────────────────────
            if verdict == "READY_FOR_HUMAN":
                target_state = (
                    "SUPERVISOR_QUEUE"
                    if exc.exception_class_id in SUPERVISOR_REQUIRED
                    else "ANALYST_QUEUE"
                )
                await _set_state(db, exc.id, target_state)
                await db.commit()
                log.info("Exception %s ready for human in %s", exception_id, target_state)
                return

            if verdict == "NEEDS_REWORK" and loop_n < max_loops:
                await _set_state(db, exc.id, "REWORK")
                await db.execute(
                    update(ExceptionRecord)
                    .where(ExceptionRecord.id == exc.id)
                    .values(loop_count=loop_n, rework_reason=rework_reason, updated_at=datetime.now(timezone.utc))
                )
                await db.commit()
                log.info("Rework needed: %s", rework_reason)
                continue

            # Failed or exhausted loops
            await _set_state(db, exc.id, "AGENT_FAILED")
            await db.commit()
            log.warning("Agent loop exhausted for exception %s", exception_id)
            return


async def _set_state(db: AsyncSession, exc_id: uuid.UUID, state: str) -> None:
    await db.execute(
        update(ExceptionRecord)
        .where(ExceptionRecord.id == exc_id)
        .values(state=state, updated_at=datetime.now(timezone.utc))
    )
    await db.commit()
