import json
import time
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from shared.models import AgentExecution, ExceptionRecord
from shared.llm.claude_provider import ClaudeProvider
from shared.llm.provider import LLMMessage
from shared.config import get_settings
from prompts.executor_system import EXECUTOR_SYSTEM_PROMPT
from tools.registry import TOOL_DEFINITIONS
from tools.handlers import TOOL_HANDLERS


async def run_executor(
    exception_id: str,
    plan_id: str,
    plan: dict,
    loop_iteration: int,
    db: AsyncSession,
) -> dict:
    settings = get_settings()
    t0 = time.time()
    tool_calls_log = []

    exc = (await db.execute(
        select(ExceptionRecord).where(ExceptionRecord.id == uuid.UUID(exception_id))
    )).scalar_one_or_none()
    if not exc:
        raise ValueError(f"Exception {exception_id} not found")

    async def dispatch_tool(tool_name: str, tool_input: dict) -> dict:
        handler = TOOL_HANDLERS.get(tool_name)
        if not handler:
            return {"error": f"Unknown tool: {tool_name}"}
        t_start = time.time()
        result = await handler(tool_input, db)
        t_end = time.time()
        tool_calls_log.append({
            "tool": tool_name,
            "input": tool_input,
            "output": result,
            "latency_ms": int((t_end - t_start) * 1000),
        })
        return result

    provider = ClaudeProvider(
        api_key=settings.anthropic_api_key,
        model=settings.executor_model,
        tool_dispatcher=dispatch_tool,
    )

    messages = [
        LLMMessage(role="system", content=EXECUTOR_SYSTEM_PROMPT),
        LLMMessage(role="user", content=f"""Execute this investigation plan for CAT exception {exception_id}.

## Exception Summary
- Class: {exc.class_name} (EC-{exc.exception_class_id:03d})
- Rule: {exc.rule_citation}
- Field: {exc.field_name}
- Expected: {exc.expected_value}
- Actual: {exc.actual_value}
- Event ID: {exc.event_id}

## Investigation Plan
{json.dumps(plan, indent=2)}

Call the tools as specified in the plan. After completing all tool calls, output the EvidenceBundle JSON."""),
    ]

    response = await provider.complete(messages, tools=TOOL_DEFINITIONS, max_tokens=4096)

    text = response.content.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    try:
        evidence_bundle = json.loads(text)
    except json.JSONDecodeError:
        evidence_bundle = {"raw": text, "tool_calls_summary": [], "parse_error": True}

    latency_ms = int((time.time() - t0) * 1000)

    execution = AgentExecution(
        exception_id=uuid.UUID(exception_id),
        plan_id=uuid.UUID(plan_id) if plan_id else None,
        loop_iteration=loop_iteration,
        model=settings.executor_model,
        tool_calls=tool_calls_log,
        evidence_bundle=evidence_bundle,
        input_tokens=response.input_tokens,
        output_tokens=response.output_tokens,
        cache_read_tokens=response.cache_read_tokens,
        latency_ms=latency_ms,
    )
    db.add(execution)
    await db.flush()

    return {
        "execution_id": str(execution.id),
        "evidence_bundle": evidence_bundle,
        "tool_calls": tool_calls_log,
        "latency_ms": latency_ms,
    }
