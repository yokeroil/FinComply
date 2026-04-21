import json
import time
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.models import AgentPlan, Playbook, ExceptionRecord
from shared.llm.claude_provider import ClaudeProvider
from shared.llm.provider import LLMMessage
from shared.config import get_settings
from prompts.planner_system import PLANNER_SYSTEM_PROMPT


async def run_planner(
    exception_id: str,
    loop_iteration: int,
    rework_reason: str | None,
    db: AsyncSession,
) -> dict:
    settings = get_settings()
    t0 = time.time()

    # Load exception
    exc = (await db.execute(
        select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id))
    )).scalar_one_or_none()
    if not exc:
        raise ValueError(f"Exception {exception_id} not found")

    # Load playbook
    pb = (await db.execute(
        select(Playbook).where(Playbook.exception_class_id == exc.exception_class_id)
    )).scalar_one_or_none()

    playbook_text = json.dumps(pb.investigation_steps if pb else [], indent=2)

    rework_context = f"\n\nPrevious attempt failed: {rework_reason}" if rework_reason else ""

    provider = ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.planner_model)

    messages = [
        LLMMessage(role="system", content=PLANNER_SYSTEM_PROMPT),
        LLMMessage(role="user", content=f"""Analyze this CAT compliance exception and produce an investigation plan.

## Exception
{json.dumps({
    "exception_id": str(exc.id),
    "class_id": exc.exception_class_id,
    "class_name": exc.class_name,
    "rule_citation": exc.rule_citation,
    "authorization_tier": exc.authorization_tier,
    "severity": exc.severity,
    "event_id": exc.event_id,
    "symbol": exc.symbol,
    "field_name": exc.field_name,
    "expected_value": exc.expected_value,
    "actual_value": exc.actual_value,
    "raw_event": exc.raw_event,
}, indent=2)}

## Playbook Investigation Steps
{playbook_text}
{rework_context}

Produce the investigation plan as JSON."""),
    ]

    response = await provider.complete(messages, max_tokens=2048)

    # Parse JSON from response
    text = response.content.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        plan_json = json.loads(text)
    except json.JSONDecodeError:
        plan_json = {"raw": text, "parse_error": True}

    latency_ms = int((time.time() - t0) * 1000)

    plan = AgentPlan(
        exception_id=uuid.UUID(exception_id),
        loop_iteration=loop_iteration,
        model=settings.planner_model,
        plan_json=plan_json,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        cache_read_tokens=response.cache_read_tokens,
        latency_ms=latency_ms,
    )
    db.add(plan)
    await db.flush()

    return {"plan_id": str(plan.id), "plan": plan_json, "latency_ms": latency_ms}
