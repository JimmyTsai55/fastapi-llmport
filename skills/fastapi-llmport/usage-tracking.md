# Token Usage and Cost Tracking

This document explains how to aggregate LLM token usage and convert it to cost within Clean Architecture.

> Prerequisite: the unified `LLMUsage` type and `LLMResponse.usage` are covered in [llm-integration.md](llm-integration.md) Section 2.

---

## 1. Principles

| Principle | Description |
|------|------|
| **Single source** | All token counts come from the `LLMUsage` returned by the Adapter; the Service never estimates them itself |
| **Separate billing from business logic** | Converting to cost is the responsibility of `UsageTracker`; the Service should not hardcode unit prices |
| **Special handling for streaming** | For streaming, usage only has a value on the **last chunk**, so aggregation must wait until the stream ends |

---

## 2. Pricing Configuration

Unit prices change over time, so manage them centrally in the settings file (USD / per 1M tokens):

```python
# core/config.py
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # model -> {input, output}, unit: USD / 1M tokens
    model_pricing: dict[str, dict[str, float]] = {
        "gpt-4o":                  {"input": 2.5,  "output": 10.0},
        "gpt-4o-mini":             {"input": 0.15, "output": 0.6},
        "gemini-2.0-flash":        {"input": 0.1,  "output": 0.4},
        "claude-sonnet-4-20250514": {"input": 3.0, "output": 15.0},
    }
```

---

## 3. UsageTracker

Place it in `core/usage.py`, with no external dependencies — pure computation plus accumulation:

```python
# core/usage.py
from dataclasses import dataclass, field

from app.protocols.llm import LLMUsage


@dataclass
class CallCost:
    model: str
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float


@dataclass
class UsageTracker:
    """Accumulates the tokens and cost of all LLM calls within one request (or one session)"""

    pricing: dict[str, dict[str, float]]
    calls: list[CallCost] = field(default_factory=list)

    def record(self, model: str, usage: LLMUsage | None) -> CallCost | None:
        if usage is None:
            return None
        price = self.pricing.get(model, {"input": 0.0, "output": 0.0})
        cost = (
            usage.prompt_tokens / 1_000_000 * price["input"]
            + usage.completion_tokens / 1_000_000 * price["output"]
        )
        call = CallCost(
            model=model,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            cost_usd=round(cost, 6),
        )
        self.calls.append(call)
        return call

    @property
    def total_tokens(self) -> int:
        return sum(c.prompt_tokens + c.completion_tokens for c in self.calls)

    @property
    def total_cost_usd(self) -> float:
        return round(sum(c.cost_usd for c in self.calls), 6)
```

---

## 4. Dependency Injection

One independent tracker per request (request-scoped):

```python
# api/v1/deps.py
from typing import Annotated

from fastapi import Depends

from app.core.config import settings
from app.core.usage import UsageTracker


def get_usage_tracker() -> UsageTracker:
    return UsageTracker(pricing=settings.model_pricing)


UsageTrackerDep = Annotated[UsageTracker, Depends(get_usage_tracker)]
```

---

## 5. Aggregating in the UseCase

```python
# use_cases/analyze.py
import logging

from app.core.usage import UsageTracker
from app.protocols.llm import LLMMessage, LLMProtocol

logger = logging.getLogger(__name__)


class AnalyzeUseCase:
    def __init__(self, client: LLMProtocol, tracker: UsageTracker, model: str) -> None:
        self._client = client
        self._tracker = tracker
        self._model = model

    async def execute(self, text: str) -> str:
        response = await self._client.chat([LLMMessage(role="user", content=text)])

        # Record this call
        call = self._tracker.record(self._model, response.usage)
        if call:
            logger.info(
                "LLM call model=%s in=%d out=%d cost=$%.6f",
                call.model, call.prompt_tokens, call.completion_tokens, call.cost_usd,
            )
        return response.content
```

---

## 6. Token Aggregation for Streaming

Streaming cannot record costs mid-stream — only the last chunk carries `usage`:

```python
async def execute_stream(self, prompt: str):
    messages = [LLMMessage(role="user", content=prompt)]
    async for chunk in self._client.stream(messages):
        if chunk.usage is not None:        # Only the closing chunk has a value
            self._tracker.record(self._model, chunk.usage)
        yield chunk
```

> Details: OpenAI streaming needs `stream_options={"include_usage": True}`, Anthropic uses `get_final_message()`, see [llm-integration.md](llm-integration.md) Section 6.

---

## 7. Integration with Responses and Logging

Put the cost into the API response header or body for easy consumption by the frontend/monitoring:

```python
@router.post("/analyze")
async def analyze(req: AnalyzeRequest, client: LLMClientDep, tracker: UsageTrackerDep):
    result = await AnalyzeUseCase(client, tracker, settings.active_model).execute(req.text)
    return {
        "result": result,
        "usage": {
            "total_tokens": tracker.total_tokens,
            "cost_usd": tracker.total_cost_usd,
        },
    }
```

| Integration Point | Approach |
|--------|------|
| Logging | Log one line after each `record()` (see Section 5), with the same format as [logging.md](logging.md) |
| Monitoring | Push `total_cost_usd` to metrics (Prometheus counter) |
| Budget guard | At the start of the UseCase, check whether `tracker.total_cost_usd` exceeds the limit; reject if it does |

---

## 8. Relationship to Other Specifications

| Topic | Document |
|------|------|
| `LLMUsage` type definition | [llm-integration.md](llm-integration.md) Section 2 |
| When streaming usage becomes available | [streaming.md](streaming.md) Section 3 |
| Logging format | [logging.md](logging.md) |
