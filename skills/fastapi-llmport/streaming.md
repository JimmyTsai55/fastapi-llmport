# LLM Streaming Responses (Streaming / SSE)

This document explains how to push the incremental output of `LLMProtocol.stream()` to the frontend through FastAPI.

> Prerequisite: the Protocol definition of `stream()` and the three Adapter implementations are covered in [llm-integration.md](llm-integration.md) Section 6. This document focuses only on the **API layer and frontend integration**.

---

## 1. Why SSE Instead of Raw Chunked

| Approach | Use Case | Notes |
|------|------|------|
| **SSE (Server-Sent Events)** | ✅ Recommended for LLM streaming | Native browser `EventSource`, built-in reconnection, event typing, one-way is sufficient |
| Plain `StreamingResponse` (text/plain) | Simple scenarios | Frontend must handle chunking itself, no event semantics |
| WebSocket | When bidirectional interaction is needed | Higher overhead, unnecessary for a pure "server → frontend" stream |

LLM streaming is "server pushes one-way, frontend displays token-by-token", so **SSE is the best default**.

---

## 2. Layer Responsibilities

```
API layer (api/v1/chat.py)          ← Builds SSE format, StreamingResponse, disconnect handling
    │ calls
UseCase layer (ChatStreamUseCase)   ← Passes through AsyncIterator[LLMStreamChunk] (no HTTP)
    │ depends on Protocol
Adapter layer                       ← Actually streams from the SDK
```

**Discipline**: SSE formatting happens only in the API layer. The UseCase only returns `AsyncIterator[LLMStreamChunk]` — it knows nothing about SSE or FastAPI.

---

## 3. SSE Endpoint Implementation

```python
# api/v1/chat.py
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.v1.deps import LLMClientDep
from app.schemas.chat import ChatRequest
from app.use_cases.chat_stream import ChatStreamUseCase

router = APIRouter()


def _sse(event: str, data: dict) -> str:
    """Build a single SSE message (note: must end with two newlines)"""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, client: LLMClientDep) -> StreamingResponse:
    use_case = ChatStreamUseCase(client)

    async def event_generator() -> AsyncIterator[str]:
        try:
            async for chunk in use_case.execute(request.prompt):
                if chunk.delta:
                    yield _sse("delta", {"text": chunk.delta})
                # The last chunk carries usage → closing event
                if chunk.usage is not None:
                    yield _sse("done", {
                        "finish_reason": chunk.finish_reason,
                        "prompt_tokens": chunk.usage.prompt_tokens,
                        "completion_tokens": chunk.usage.completion_tokens,
                    })
        except Exception as e:
            # The stream has already started; the HTTP status code can no longer be changed,
            # so the frontend can only be notified via an error event
            yield _sse("error", {"message": str(e)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable nginx buffering to prevent the stream from stalling
        },
    )
```

---

## 4. Frontend Integration (EventSource)

`EventSource` only supports GET. There are two ways to stream over POST:

1. **Switch to GET + query/path** (simplest, suitable for short prompts)
2. **Use `fetch` + `ReadableStream` to read SSE yourself** (POST can carry a body, recommended)

### Option 2: fetch reading SSE (supports POST body)

```javascript
const resp = await fetch("/api/v1/chat/stream", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ prompt }),
});

const reader = resp.body.getReader();
const decoder = new TextDecoder();
let buffer = "";

while (true) {
  const { value, done } = await reader.read();
  if (done) break;
  buffer += decoder.decode(value, { stream: true });

  // SSE separates events with a blank line
  const events = buffer.split("\n\n");
  buffer = events.pop();  // The last segment may be incomplete; keep it for next time

  for (const raw of events) {
    const line = raw.split("\n").find((l) => l.startsWith("data: "));
    if (!line) continue;
    const data = JSON.parse(line.slice(6));
    // Update the UI based on event type (delta token-by-token, done to close, error to display the error)
    appendToUI(data.text ?? "");
  }
}
```

---

## 5. Common Issues

| Symptom | Cause | Solution |
|------|------|------|
| Frontend waits for everything to finish, then displays all at once | Reverse proxy (nginx) buffering | Set `X-Accel-Buffering: no`, nginx `proxy_buffering off` |
| Token counts never arrive | OpenAI `include_usage` not set | `stream_options={"include_usage": True}` |
| Mid-stream error can't return the correct HTTP code | Headers already sent | Notify the frontend via an `error` event instead, see Section 3 |
| Chinese characters become garbled | Multi-byte character split across chunks | Frontend `TextDecoder({stream:true})`; backend should not split bytes manually |
| Client keeps waiting after the stream ends | No end signal sent | Send a `done` event at the end; the frontend closes upon receiving it |

---

## 6. Relationship to Other Specifications

| Topic | Document |
|------|------|
| `stream()` interface and Adapter implementations | [llm-integration.md](llm-integration.md) Section 6 |
| Token aggregation and billing after the stream ends | [usage-tracking.md](usage-tracking.md) |
| Retrying transient errors before streaming | [error-handling.md](error-handling.md) Section 6 |
