import json
import time
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.models import AgentEvaluation, ExceptionRecord
from shared.llm.claude_provider import ClaudeProvider
from shared.llm.provider import LLMMessage
from shared.config import get_settings
from prompts.evaluator_system import EVALUATOR_SYSTEM_PROMPT


async def run_evaluator(
    exception_id: str,
    execution_id: str,
    plan: dict,
    evidence_bundle: dict,
    loop_iteration: int,
    db: AsyncSession,
) -> dict:
    settings = get_settings()
    t0 = time.time()

    exc = (await db.execute(
        select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id))
    )).scalar_one_or_none()
    if not exc:
        raise ValueError(f"Exception {exception_id} not found")

    # ─── Step 1: Numeric hard block (no LLM) ─────────────────────────────────
    proposed = evidence_bundle.get("proposed_correction", {})
    proposed_value = proposed.get("corrected_value")
    dse_expected = exc.expected_value

    if proposed_value and dse_expected:
        # Only block numeric fields where DSE provides an exact value
        numeric_fields = {"quantity", "price"}
        if exc.field_name in numeric_fields:
            try:
                if abs(float(proposed_value) - float(dse_expected)) > 0.01:
                    eval_result = {
                        "verdict": "NEEDS_REWORK",
                        "confidence_score": 0.0,
                        "rework_reason": (
                            f"Numeric hard block: proposed {exc.field_name}={proposed_value} "
                            f"does not match DSE value={dse_expected}. "
                            "Numeric corrections must match DSE-computed values exactly."
                        ),
                        "evaluation_breakdown": {
                            "rule_citation_accurate": None,
                            "evidence_sufficient": None,
                            "logic_sound": False,
                            "wsp_ready": False,
                        },
                        "recommendation": "Rework required: correct the numeric field value to match DSE output.",
                    }
                    return await _save_evaluation(
                        eval_result, exception_id, execution_id, loop_iteration, 0, db, settings
                    )
            except (TypeError, ValueError):
                pass

    # ─── Step 2: LLM evaluation ───────────────────────────────────────────────
    provider = ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.evaluator_model)

    messages = [
        LLMMessage(role="system", content=EVALUATOR_SYSTEM_PROMPT),
        LLMMessage(role="user", content=f"""Evaluate this investigation for CAT exception {exception_id}.

## Exception
- Class: {exc.class_name} (EC-{exc.exception_class_id:03d})
- Rule: {exc.rule_citation}
- Authorization tier: {exc.authorization_tier}
- Field: {exc.field_name}
- DSE Expected: {exc.expected_value}
- DSE Actual: {exc.actual_value}

## Investigation Plan
{json.dumps(plan, indent=2)}

## Evidence Bundle (from Executor)
{json.dumps(evidence_bundle, indent=2)}

Evaluate and output the EvaluationResult JSON."""),
    ]

    response = await provider.complete(messages, max_tokens=1024)

    text = response.content.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        eval_result = json.loads(text)
    except json.JSONDecodeError:
        eval_result = {
            "verdict": "NEEDS_REWORK",
            "confidence_score": 0.0,
            "rework_reason": "Evaluator response parse error",
            "evaluation_breakdown": {},
            "recommendation": "Retry agent loop",
        }

    latency_ms = int((time.time() - t0) * 1000)
    return await _save_evaluation(
        eval_result, exception_id, execution_id, loop_iteration, latency_ms, db, settings
    )


async def _save_evaluation(
    eval_result: dict,
    exception_id: str,
    execution_id: str,
    loop_iteration: int,
    latency_ms: int,
    db: AsyncSession,
    settings,
) -> dict:
    verdict = eval_result.get("verdict", "NEEDS_REWORK")
    confidence = eval_result.get("confidence_score", 0.0)
    rework_reason = eval_result.get("rework_reason")

    ev = AgentEvaluation(
        exception_id=uuid.UUID(exception_id),
        execution_id=uuid.UUID(execution_id) if execution_id else None,
        loop_iteration=loop_iteration,
        model=settings.evaluator_model,
        verdict=verdict,
        confidence_score=confidence,
        rework_reason=rework_reason,
        evaluation_json=eval_result,
        latency_ms=latency_ms,
    )
    db.add(ev)
    await db.flush()

    return {
        "evaluation_id": str(ev.id),
        "verdict": verdict,
        "confidence_score": confidence,
        "rework_reason": rework_reason,
        "evaluation": eval_result,
        "latency_ms": latency_ms,
    }
