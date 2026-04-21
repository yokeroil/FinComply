import time
from typing import Optional, Callable, Awaitable
import anthropic
from .provider import LLMProvider, LLMMessage, LLMResponse


class ClaudeProvider(LLMProvider):
    def __init__(
        self,
        api_key: str,
        model: str,
        tool_dispatcher: Optional[Callable[[str, dict], Awaitable[dict]]] = None,
    ):
        self._client = anthropic.AsyncAnthropic(api_key=api_key)
        self._model = model
        self._tool_dispatcher = tool_dispatcher

    async def complete(
        self,
        messages: list[LLMMessage],
        tools: Optional[list[dict]] = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> LLMResponse:
        system_blocks = []
        history = []

        for msg in messages:
            if msg.role == "system":
                system_blocks.append({
                    "type": "text",
                    "text": msg.content if isinstance(msg.content, str) else str(msg.content),
                    "cache_control": {"type": "ephemeral"},
                })
            else:
                history.append({"role": msg.role, "content": msg.content})

        t0 = time.time()
        total_input = 0
        total_output = 0
        total_cache_read = 0
        final_text = ""

        while True:
            kwargs: dict = dict(
                model=self._model,
                max_tokens=max_tokens,
                temperature=temperature,
                messages=history,
            )
            if system_blocks:
                kwargs["system"] = system_blocks
            if tools:
                kwargs["tools"] = tools

            response = await self._client.messages.create(**kwargs)

            total_input += response.usage.input_tokens
            total_output += response.usage.output_tokens
            total_cache_read += getattr(response.usage, "cache_read_input_tokens", 0)

            if response.stop_reason == "end_turn":
                for block in response.content:
                    if hasattr(block, "text"):
                        final_text = block.text
                break

            if response.stop_reason == "tool_use" and self._tool_dispatcher:
                tool_results = []
                for block in response.content:
                    if block.type == "tool_use":
                        try:
                            tool_output = await self._tool_dispatcher(block.name, block.input)
                        except Exception as e:
                            tool_output = {"error": str(e)}
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": str(tool_output),
                        })

                history.append({"role": "assistant", "content": response.content})
                history.append({"role": "user", "content": tool_results})
                continue

            # No tool dispatcher or unexpected stop reason
            for block in response.content:
                if hasattr(block, "text"):
                    final_text = block.text
            break

        latency_ms = int((time.time() - t0) * 1000)

        return LLMResponse(
            content=final_text,
            input_tokens=total_input,
            output_tokens=total_output,
            cache_read_tokens=total_cache_read,
            stop_reason=response.stop_reason,
            raw=response,
        )
