# LLM Integration Guide

This document explains how to integrate different LLM SDKs within Clean Architecture, and how to specify which package to use and how to call it.

---

## 1. SDK Selection Mechanism

### Architectural Principle

In Clean Architecture, **SDK selection happens in the Infrastructure layer**, not the Service layer:

```
┌─────────────────────────────────────────────────────────────────┐
│  Service layer (unaware of any concrete SDK)                      │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  Knows only LLMProtocol, not OpenAI/Gemini/Anthropic       │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ depends on Protocol (abstraction)
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│  Protocol layer (defines a unified interface)                     │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │  LLMProtocol: generate(), chat(), stream(), structured() │  │
│  │  EmbedderProtocol: embed()  (separate port)               │  │
│  └───────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ▲
                              │ implements Protocol
                              │
┌─────────────────────────────────────────────────────────────────┐
│  Adapter layer (knows the concrete SDK)                           │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
│  │ OpenAI      │  │ Gemini      │  │ Anthropic   │              │
│  │ Adapter     │  │ Adapter     │  │ Adapter     │              │
│  └─────────────┘  └─────────────┘  └─────────────┘              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ depends on
                              ▼
                    ┌─────────────────┐
                    │  External SDK    │
                    │  openai/genai/.. │
                    └─────────────────┘
```

### Key Decision Points

SDK selection is controlled in the following three places:

| Decision point | File location | Description |
|--------|----------|------|
| **1. Settings file** | `core/config.py` | Defines which Provider and Model to use |
| **2. Dependency injection** | `api/v1/deps.py` | Builds the corresponding Adapter based on settings |
| **3. Client factory** | `core/clients.py` | Initializes the concrete SDK Client |

---

## 2. Implementation Template

### 1. Settings File Defines the Provider

```python
# core/config.py
from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    """Application settings"""

    # LLM Provider selection
    llm_provider: Literal["openai", "gemini", "anthropic"] = "openai"

    # Model name for each Provider
    openai_model: str = "gpt-4o"
    gemini_model: str = "gemini-2.0-flash"
    anthropic_model: str = "claude-sonnet-4-20250514"

    # Embedding is independent of chat: it can use a different Provider (Anthropic has no native embedding)
    embedding_provider: Literal["openai", "gemini"] = "openai"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_embedding_model: str = "text-embedding-004"

    # API Keys (read from environment variables)
    openai_api_key: str | None = None
    google_api_key: str | None = None
    anthropic_api_key: str | None = None

    @property
    def active_model(self) -> str:
        """Get the model name for the current Provider"""
        model_map = {
            "openai": self.openai_model,
            "gemini": self.gemini_model,
            "anthropic": self.anthropic_model,
        }
        return model_map[self.llm_provider]

    @property
    def active_api_key(self) -> str:
        """Get the API Key for the current Provider"""
        key_map = {
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
            "anthropic": self.anthropic_api_key,
        }
        key = key_map[self.llm_provider]
        if not key:
            raise ValueError(f"Missing API key for {self.llm_provider}")
        return key


settings = Settings()
```

### 2. Define a Unified Protocol

```python
# protocols/llm.py
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol, TypeVar, runtime_checkable

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LLMConfig:
    """LLM call settings"""
    temperature: float = 0.7
    max_tokens: int | None = None
    top_p: float | None = None
    stop_sequences: list[str] | None = None


@dataclass(frozen=True)
class LLMMessage:
    """Message structure"""
    role: str  # "system", "user", "assistant"
    content: str


@dataclass(frozen=True)
class LLMUsage:
    """Token usage (unified format)"""
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(frozen=True)
class LLMResponse:
    """LLM response"""
    content: str
    model: str
    usage: LLMUsage | None = None
    finish_reason: str | None = None


@dataclass(frozen=True)
class LLMStreamChunk:
    """Streaming chunk

    During streaming, delta is emitted chunk-by-chunk; usage usually has a value
    only on the final chunk.
    """
    delta: str
    finish_reason: str | None = None
    usage: LLMUsage | None = None


@runtime_checkable
class LLMProtocol(Protocol):
    """LLM (chat completion) abstract interface

    Four capabilities: single-shot generation, chat, streaming, and structured output —
    all of the same kind: "take messages, produce text".
    Text embedding is a different kind of capability, kept separate in EmbedderProtocol (see Section 9).
    The Service/UseCase layer knows only this interface and never touches any concrete SDK type.
    """

    async def generate(
        self,
        prompt: str,
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        """Single-shot generation"""
        ...

    async def chat(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        """Conversational generation"""
        ...

    def stream(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        """Streaming generation (returned chunk-by-chunk)

        Implemented as an async generator (`async def stream(...)` + `yield`, see each Adapter).
        The caller iterates with `async for chunk in client.stream(...)`; **do not await** the call itself.
        See streaming.md for details.
        """
        ...

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        config: LLMConfig | None = None,
    ) -> T:
        """Structured output: ask the model to return JSON conforming to a Pydantic schema and parse it.

        Raises LLMParseError on parse failure; see Section 7 for details.
        """
        ...
```

### 2b. Define EmbedderProtocol (separate port)

Text embedding is a different kind of capability, separated into its own Protocol with only `embed()`. This way a chat provider (such as Anthropic) does not have to pretend to support embedding.

```python
# protocols/embedder.py
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.protocols.llm import LLMUsage  # shared token-accounting type


@dataclass(frozen=True)
class EmbeddingResult:
    """Text embedding result

    vectors[i] corresponds to the vector for input texts[i]; the dimensionality is
    determined by the embedding model.
    """
    vectors: list[list[float]]
    model: str
    usage: LLMUsage | None = None


@runtime_checkable
class EmbedderProtocol(Protocol):
    """Text embedding abstract interface (completely separate from LLMProtocol)"""

    async def embed(self, texts: list[str]) -> EmbeddingResult:
        """Convert multiple pieces of text into vectors. Only responsible for calling the cloud AI to obtain vectors, not for storage or retrieval."""
        ...
```

### 3. Adapter Implementation for Each Provider

```python
# adapters/openai_adapter.py
from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from app.protocols.llm import (
    LLMConfig,
    LLMMessage,
    LLMProtocol,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    T,
)


class OpenAIAdapter:
    """OpenAI SDK adapter"""

    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self._client = client
        self._model = model

    def _to_sdk_messages(self, messages: list[LLMMessage]) -> list[dict]:
        """Convert to OpenAI format"""
        return [{"role": m.role, "content": m.content} for m in messages]

    async def generate(
        self,
        prompt: str,
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        messages = [LLMMessage(role="user", content=prompt)]
        return await self.chat(messages, config)

    async def chat(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        config = config or LLMConfig()

        response = await self._client.chat.completions.create(
            model=self._model,
            messages=self._to_sdk_messages(messages),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            stop=config.stop_sequences,
        )

        return LLMResponse(
            content=response.choices[0].message.content,
            model=response.model,
            usage=LLMUsage(
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=response.usage.completion_tokens,
            ) if response.usage else None,
            finish_reason=response.choices[0].finish_reason,
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        config = config or LLMConfig()

        # stream_options makes the final chunk carry usage (OpenAI streaming does not return usage by default)
        stream = await self._client.chat.completions.create(
            model=self._model,
            messages=self._to_sdk_messages(messages),
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            stop=config.stop_sequences,
            stream=True,
            stream_options={"include_usage": True},
        )

        async for chunk in stream:
            usage = None
            if chunk.usage:
                usage = LLMUsage(
                    prompt_tokens=chunk.usage.prompt_tokens,
                    completion_tokens=chunk.usage.completion_tokens,
                )
            # The final chunk carrying usage may have empty choices
            if not chunk.choices:
                yield LLMStreamChunk(delta="", usage=usage)
                continue
            choice = chunk.choices[0]
            yield LLMStreamChunk(
                delta=choice.delta.content or "",
                finish_reason=choice.finish_reason,
                usage=usage,
            )

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        config: LLMConfig | None = None,
    ) -> T:
        config = config or LLMConfig()

        # OpenAI structured outputs: pass the Pydantic class directly; the SDK guarantees schema conformance
        response = await self._client.chat.completions.parse(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            temperature=config.temperature,
            response_format=schema,
        )
        parsed = response.choices[0].message.parsed
        if parsed is None:
            from app.exceptions.llm import LLMParseError
            raise LLMParseError("OpenAI returned parsed=None (possibly refused or truncated)")
        return parsed
```

```python
# adapters/gemini_adapter.py
from collections.abc import AsyncIterator

from google import genai

from app.protocols.llm import (
    LLMConfig,
    LLMMessage,
    LLMProtocol,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    T,
)


class GeminiAdapter:
    """Google Gemini SDK adapter"""

    def __init__(self, client: genai.Client, model: str) -> None:
        self._client = client
        self._model = model

    def _to_sdk_config(self, config: LLMConfig) -> genai.types.GenerateContentConfig:
        """Convert to Gemini format"""
        return genai.types.GenerateContentConfig(
            temperature=config.temperature,
            max_output_tokens=config.max_tokens,
            top_p=config.top_p,
            stop_sequences=config.stop_sequences,
        )

    def _to_contents(self, messages: list[LLMMessage]) -> list[dict]:
        """Convert message format (system is handled by system_instruction and skipped here)"""
        contents = []
        for msg in messages:
            if msg.role == "system":
                continue
            contents.append({
                "role": "user" if msg.role == "user" else "model",
                "parts": [{"text": msg.content}],
            })
        return contents

    def _to_usage(self, response) -> LLMUsage | None:
        meta = getattr(response, "usage_metadata", None)
        if not meta:
            return None
        return LLMUsage(
            prompt_tokens=meta.prompt_token_count,
            completion_tokens=meta.candidates_token_count,
        )

    async def generate(
        self,
        prompt: str,
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        config = config or LLMConfig()

        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=self._to_sdk_config(config),
        )

        return LLMResponse(
            content=response.text,
            model=self._model,
            usage=self._to_usage(response),
            finish_reason=response.candidates[0].finish_reason.name
            if response.candidates else None,
        )

    async def chat(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        config = config or LLMConfig()

        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=self._to_contents(messages),
            config=self._to_sdk_config(config),
        )

        return LLMResponse(
            content=response.text,
            model=self._model,
            usage=self._to_usage(response),
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        config = config or LLMConfig()

        # Gemini carries cumulative usage_metadata on every chunk, but to align with the
        # "usage only on the final chunk" contract used by other Providers, we keep only the
        # last value and emit it once streaming finishes.
        stream = await self._client.aio.models.generate_content_stream(
            model=self._model,
            contents=self._to_contents(messages),
            config=self._to_sdk_config(config),
        )

        last_usage: LLMUsage | None = None
        async for chunk in stream:
            last_usage = self._to_usage(chunk) or last_usage
            if chunk.text:
                yield LLMStreamChunk(delta=chunk.text)  # no usage mid-stream
        # Closing chunk: attach the final usage only here (aligned with OpenAI/Anthropic)
        yield LLMStreamChunk(delta="", usage=last_usage)

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        config: LLMConfig | None = None,
    ) -> T:
        config = config or LLMConfig()

        sdk_config = genai.types.GenerateContentConfig(
            temperature=config.temperature,
            max_output_tokens=config.max_tokens,
            response_mime_type="application/json",
            response_schema=schema,  # pass the Pydantic class directly
        )
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=sdk_config,
        )

        # The SDK has already parsed it for direct use; validate once more with Pydantic to be safe
        from app.exceptions.llm import LLMParseError
        try:
            return schema.model_validate_json(response.text)
        except Exception as e:
            raise LLMParseError(f"Gemini JSON parse failed: {e}") from e
```

```python
# adapters/anthropic_adapter.py
from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic

from app.protocols.llm import (
    LLMConfig,
    LLMMessage,
    LLMProtocol,
    LLMResponse,
    LLMStreamChunk,
    LLMUsage,
    T,
)


class AnthropicAdapter:
    """Anthropic Claude SDK adapter

    Differences between Anthropic and OpenAI/Gemini:
    - system is not placed in messages, but is a separate system parameter
    - max_tokens is required
    - streaming uses the client.messages.stream() context manager
    """

    DEFAULT_MAX_TOKENS = 4096

    def __init__(self, client: AsyncAnthropic, model: str) -> None:
        self._client = client
        self._model = model

    def _split(self, messages: list[LLMMessage]) -> tuple[str | None, list[dict]]:
        """Split out system from the regular messages"""
        system = None
        sdk_messages = []
        for m in messages:
            if m.role == "system":
                system = m.content
            else:
                sdk_messages.append({"role": m.role, "content": m.content})
        return system, sdk_messages

    async def generate(
        self,
        prompt: str,
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        return await self.chat([LLMMessage(role="user", content=prompt)], config)

    async def chat(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> LLMResponse:
        config = config or LLMConfig()
        system, sdk_messages = self._split(messages)

        response = await self._client.messages.create(
            model=self._model,
            system=system or "",
            messages=sdk_messages,
            max_tokens=config.max_tokens or self.DEFAULT_MAX_TOKENS,
            temperature=config.temperature,
            top_p=config.top_p,
            stop_sequences=config.stop_sequences,
        )

        return LLMResponse(
            content="".join(b.text for b in response.content if b.type == "text"),
            model=response.model,
            usage=LLMUsage(
                prompt_tokens=response.usage.input_tokens,
                completion_tokens=response.usage.output_tokens,
            ),
            finish_reason=response.stop_reason,
        )

    async def stream(
        self,
        messages: list[LLMMessage],
        config: LLMConfig | None = None,
    ) -> AsyncIterator[LLMStreamChunk]:
        config = config or LLMConfig()
        system, sdk_messages = self._split(messages)

        async with self._client.messages.stream(
            model=self._model,
            system=system or "",
            messages=sdk_messages,
            max_tokens=config.max_tokens or self.DEFAULT_MAX_TOKENS,
            temperature=config.temperature,
        ) as stream:
            async for text in stream.text_stream:
                yield LLMStreamChunk(delta=text)
            # The complete usage is only available after streaming finishes
            final = await stream.get_final_message()
            yield LLMStreamChunk(
                delta="",
                finish_reason=final.stop_reason,
                usage=LLMUsage(
                    prompt_tokens=final.usage.input_tokens,
                    completion_tokens=final.usage.output_tokens,
                ),
            )

    async def generate_structured(
        self,
        prompt: str,
        schema: type[T],
        config: LLMConfig | None = None,
    ) -> T:
        config = config or LLMConfig()

        # Anthropic has no native JSON schema parameter; use tool use to force structured output
        tool = {
            "name": "respond",
            "description": "Respond in a structured format",
            "input_schema": schema.model_json_schema(),
        }
        response = await self._client.messages.create(
            model=self._model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=config.max_tokens or self.DEFAULT_MAX_TOKENS,
            tools=[tool],
            tool_choice={"type": "tool", "name": "respond"},
        )

        from app.exceptions.llm import LLMParseError
        for block in response.content:
            if block.type == "tool_use":
                return schema.model_validate(block.input)
        raise LLMParseError("Anthropic did not return a tool_use result")
```

### 3b. Embedder Adapter Implementation

A separate class from the chat adapter (even for the same provider, which may share the underlying SDK client). Anthropic is not in this list — it has no embedding.

```python
# adapters/openai_embedder.py
from openai import AsyncOpenAI

from app.protocols.embedder import EmbeddingResult
from app.protocols.llm import LLMUsage


class OpenAIEmbedder:
    def __init__(self, client: AsyncOpenAI, model: str = "text-embedding-3-small") -> None:
        self._client = client
        self._model = model

    async def embed(self, texts: list[str]) -> EmbeddingResult:
        response = await self._client.embeddings.create(model=self._model, input=texts)
        return EmbeddingResult(
            vectors=[item.embedding for item in response.data],
            model=response.model,
            usage=LLMUsage(
                prompt_tokens=response.usage.prompt_tokens,
                completion_tokens=0,  # embedding has no completion tokens
            ) if response.usage else None,
        )
```

```python
# adapters/gemini_embedder.py
from google import genai

from app.protocols.embedder import EmbeddingResult


class GeminiEmbedder:
    def __init__(self, client: genai.Client, model: str = "text-embedding-004") -> None:
        self._client = client
        self._model = model

    async def embed(self, texts: list[str]) -> EmbeddingResult:
        response = await self._client.aio.models.embed_content(
            model=self._model, contents=texts
        )
        return EmbeddingResult(
            vectors=[e.values for e in response.embeddings],
            model=self._model,
        )
```

> When pairing Anthropic chat with embeddings, simply drop in a `VoyageEmbedder` (Voyage AI) here — the interface is the same.

### 4. Dependency Injection Configuration

```python
# api/v1/deps.py
from typing import Annotated

from fastapi import Depends

from app.adapters.openai_adapter import OpenAIAdapter
from app.adapters.gemini_adapter import GeminiAdapter
from app.adapters.anthropic_adapter import AnthropicAdapter
from app.adapters.openai_embedder import OpenAIEmbedder
from app.adapters.gemini_embedder import GeminiEmbedder
from app.core.config import settings
from app.protocols.llm import LLMProtocol
from app.protocols.embedder import EmbedderProtocol


# =============================================================================
# SDK Client factory
# =============================================================================

def get_llm_client() -> LLMProtocol:
    """
    Get the corresponding LLM Client based on settings

    This is the key decision point for SDK selection
    """
    provider = settings.llm_provider

    if provider == "openai":
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        return OpenAIAdapter(client, settings.openai_model)

    elif provider == "gemini":
        from google import genai
        client = genai.Client(api_key=settings.google_api_key)
        return GeminiAdapter(client, settings.gemini_model)

    elif provider == "anthropic":
        from anthropic import AsyncAnthropic
        client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        return AnthropicAdapter(client, settings.anthropic_model)

    else:
        raise ValueError(f"Unknown LLM provider: {provider}")


LLMClientDep = Annotated[LLMProtocol, Depends(get_llm_client)]


# =============================================================================
# Embedder dependency (completely independent of chat; may use a different Provider)
# =============================================================================

def get_embedder() -> EmbedderProtocol:
    """Get the corresponding Embedder based on settings (embedding_provider may differ from llm_provider)"""
    provider = settings.embedding_provider

    if provider == "openai":
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        return OpenAIEmbedder(client, settings.openai_embedding_model)

    elif provider == "gemini":
        from google import genai
        client = genai.Client(api_key=settings.google_api_key)
        return GeminiEmbedder(client, settings.gemini_embedding_model)

    else:
        raise ValueError(f"Unknown embedding provider: {provider}")


EmbedderDep = Annotated[EmbedderProtocol, Depends(get_embedder)]


# =============================================================================
# Model Name dependency
# =============================================================================

def get_model_name() -> str:
    """Get the model name currently in use"""
    return settings.active_model


ModelNameDep = Annotated[str, Depends(get_model_name)]
```

### 5. Service Layer Usage (Unaware of the Concrete SDK)

```python
# services/analysis.py
from app.protocols.llm import LLMConfig, LLMProtocol, LLMResponse


class AnalysisService:
    """Analysis service - depends only on the Protocol, unaware of the concrete SDK"""

    def __init__(
        self,
        client: LLMProtocol,  # abstract interface
        model_name: str,
    ) -> None:
        self._client = client
        self._model_name = model_name

    async def analyze(self, content: str) -> str:
        """
        Run the analysis

        Note: there is no need here to know whether OpenAI or Gemini is being used
        """
        config = LLMConfig(
            temperature=0.2,
            max_tokens=4096,
        )

        prompt = f"Please analyze the following content:\n\n{content}"

        response = await self._client.generate(
            prompt=prompt,
            config=config,
        )

        return response.content
```

---

## 3. How to Tell the Model Which SDK to Use

### Method 1: Environment Variables (recommended)

```bash
# .env
LLM_PROVIDER=gemini
GEMINI_MODEL=gemini-2.0-flash
GOOGLE_API_KEY=your-api-key
```

### Method 2: Settings File Override

```python
# core/config.py
class Settings(BaseSettings):
    llm_provider: Literal["openai", "gemini", "anthropic"] = "openai"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )
```

### Method 3: Dynamic Switching at Runtime

```python
# Advanced usage: support multiple Providers existing simultaneously

def get_llm_client_by_provider(provider: str) -> LLMProtocol:
    """Get a Client based on the specified Provider"""
    # implementation same as above
    ...


# The API endpoint supports specifying a Provider
@router.post("/analyze")
async def analyze(
    request: AnalyzeRequest,
    provider: str = Query(default="openai"),  # allow the Provider to be specified per API call
):
    client = get_llm_client_by_provider(provider)
    # ...
```

---

## 4. SKILL Usage Scenarios

When a developer asks Claude, "I want to add a new LLM Provider":

1. **Reference this document** to understand the overall architecture
2. **Add an Adapter** in the `adapters/` directory
3. **Update deps.py** to add the new Provider option
4. **Update config.py** to add the new setting

When a developer asks, "How do I switch to Gemini?":

1. Set the environment variable `LLM_PROVIDER=gemini`
2. Ensure `GOOGLE_API_KEY` is set
3. Restart the application

---

## 5. Architectural Advantages

| Advantage | Description |
|------|------|
| **SDK isolation** | The Service layer is completely unaware of the concrete SDK |
| **Easy to switch** | Switching Providers requires only changing an environment variable |
| **Easy to test** | LLMProtocol can be mocked for unit testing |
| **Easy to extend** | Adding a Provider requires only implementing an Adapter |
| **Unified interface** | All Providers use the same calling convention (including streaming and structured output) |
| **Billable** | A unified `LLMUsage` lets upper layers aggregate tokens and cost; see [usage-tracking.md](usage-tracking.md) |

---

## 6. Streaming

`stream()` lets all three Providers emit output chunk-by-chunk through the same interface, while the Service/UseCase layer still knows only `LLMProtocol`.

### Pass Streaming Through in the UseCase

```python
# use_cases/chat_stream.py
from collections.abc import AsyncIterator

from app.protocols.llm import LLMConfig, LLMMessage, LLMProtocol, LLMStreamChunk


class ChatStreamUseCase:
    """Streaming chat - unaware of which SDK is underneath"""

    def __init__(self, client: LLMProtocol) -> None:
        self._client = client

    async def execute(self, prompt: str) -> AsyncIterator[LLMStreamChunk]:
        messages = [LLMMessage(role="user", content=prompt)]
        config = LLMConfig(temperature=0.7)
        async for chunk in self._client.stream(messages, config):
            yield chunk
```

### Key Considerations

| Topic | Description |
|------|------|
| **When usage is available** | Complete usage is not available mid-stream; you must wait for the **final chunk** (OpenAI requires `stream_options={"include_usage": True}`, Anthropic uses `get_final_message()`) |
| **`stream()` is not an async def** | It returns an `AsyncIterator`; the caller iterates with `async for` and must not `await client.stream(...)` |
| **Error handling** | A disconnect "after streaming has started" is hard to retry; we recommend retrying only transient errors "before the stream is established", see Section 8 |

The API layer (FastAPI `StreamingResponse` + SSE) and the wiring to the frontend `EventSource` are covered separately in [streaming.md](streaming.md).

---

## 7. Structured Output (Structured Output / JSON mode)

When you need the model to return JSON that can be passed directly to `model_validate`, use `generate_structured()` with a Pydantic schema.

### Differences Across the Three Providers

| Provider | Mechanism |
|----------|------|
| OpenAI | `chat.completions.parse(response_format=schema)` (native structured outputs, guaranteed to conform to the schema) |
| Gemini | `response_mime_type="application/json"` + `response_schema=schema` |
| Anthropic | No native parameter; force it via **tool use**: define a single tool, point `tool_choice` at it, and take the result from `tool_use.input` |

### Usage Example

```python
from pydantic import BaseModel


class Sentiment(BaseModel):
    label: str          # "positive" / "negative" / "neutral"
    confidence: float
    keywords: list[str]


# Service layer: completely unaware of how the JSON is produced underneath
result: Sentiment = await self._client.generate_structured(
    prompt=f"Analyze the sentiment of this text: {text}",
    schema=Sentiment,
)
print(result.label, result.confidence)
```

### A Unified Parse Exception

`generate_structured()` raises `LLMParseError` on parse failure, fitting into the existing exception hierarchy:

```python
# app/exceptions/llm.py
from app.exceptions.base import AppException


class LLMParseError(AppException):
    """LLM structured output parse failure

    Common causes: the model did not follow the schema, was truncated, or returned an empty value.
    """
    status_code = 502
    message = "Failed to parse structured LLM output"
```

> Cross-reference: unstructured JSON parsing with manual markdown code-block cleanup is still covered in [error-handling.md](error-handling.md) Section 7; prefer `generate_structured()` whenever it is usable.

---

## 8. Which Layer to Put Retry In

**Principle: put retry in the layer "closest to the source of failure".**

| Failure type | Where retry belongs | Reason |
|----------|-----------|------|
| Transient SDK error (429 / 5xx / timeout) | **Adapter layer** | This is an "SDK detail"; the Service should not have to recognize a 429 |
| An entire business flow needs to rerun | **UseCase layer** | This is a business decision, unrelated to SDK error codes |
| Disconnect "after streaming has started" | Usually **not retried automatically** | Already-emitted content cannot be recovered; leave it to the frontend to re-issue the request |

### Applying Retry in the Adapter Layer

Simply reuse `retry_with_backoff` from `scripts/retry.py` to wrap the call to the SDK:

```python
# adapters/openai_adapter.py (excerpt)
from app.core.retry import RetryConfig, retry_with_backoff


class OpenAIAdapter:
    def __init__(self, client, model, retry_config: RetryConfig | None = None):
        self._client = client
        self._model = model
        self._retry = retry_config or RetryConfig(max_attempts=3, base_delay=2.0)

    async def chat(self, messages, config=None):
        config = config or LLMConfig()

        async def _call():
            return await self._client.chat.completions.create(
                model=self._model,
                messages=self._to_sdk_messages(messages),
                temperature=config.temperature,
            )

        response = await retry_with_backoff(
            _call,
            config=self._retry,
            retryable_patterns=["429", "rate_limit", "overloaded", "503", "timeout"],
            context=f"openai:{self._model}",
        )
        # ...assemble LLMResponse (as before)
```

### "Retryable" Exception/Message Reference for the Three SDKs

| Provider | Retryable (transient) | Non-retryable (fail immediately) |
|----------|----------------|--------------------|
| OpenAI | `RateLimitError`(429), `APITimeoutError`, `InternalServerError`(5xx) | `BadRequestError`(400), `AuthenticationError`(401), `PermissionDeniedError`(403) |
| Gemini | `429 RESOURCE_EXHAUSTED`, `503 UNAVAILABLE`, `504` | `400 INVALID_ARGUMENT`, `403 PERMISSION_DENIED` |
| Anthropic | `RateLimitError`(429), `APIStatusError`(529 overloaded), `APITimeoutError` | `BadRequestError`(400), `AuthenticationError`(401), `PermissionDeniedError`(403) |

> Cross-reference: the full explanation of the exponential backoff formula, jitter, and 429 detection is in [error-handling.md](error-handling.md) Section 6. This section only governs "which layer to put it in".

---

## 9. Text Embedding

Text embedding is one of the cloud AI provider's APIs, but it is a **different kind** of capability from chat, so it is separated into `EmbedderProtocol` (definition in 2b, Adapter in 3b, DI in Section 4). **This skill is only responsible for "calling the cloud AI to obtain vectors"**; how vectors are chunked, where they are stored, and how similarity search is done belong to the database/retrieval layer and are outside the scope of this skill.

### Why It Is Separate from LLMProtocol

| Question | Answer |
|------|------|
| Why not put it in LLMProtocol? | generate/chat/stream/structured are all "take messages, produce text"; embed is "text → vector". Forcing them together would make the interface too fat (violating ISP). |
| What about Anthropic? | It has no native embedding, so it is **only an LLMProtocol, not an EmbedderProtocol** — no need to pretend to support it, and no need to raise `NotImplementedError`. |
| Want to use different providers for chat and embed? | You can. `llm_provider` and `embedding_provider` are independent — for example, chat with Claude and embed with OpenAI. |

### The Three Providers

| Provider | Is LLMProtocol? | Is EmbedderProtocol? | Embedding model |
|----------|:---:|:---:|------|
| OpenAI | ✅ | ✅ | `text-embedding-3-small` (1536 dimensions) |
| Gemini | ✅ | ✅ | `text-embedding-004` (768 dimensions) |
| Anthropic | ✅ | ❌ (use Voyage AI instead) | — |

### Usage Example

```python
# embedder is an injected EmbedderProtocol, independent of the chat client
result = await embedder.embed(["First piece of text", "Second piece of text"])
result.vectors[0]   # vector for the first piece, list[float]
result.model        # the embedding model used
```

### Full Flow: embed + generate_structured

Chain `embed()` and `generate_structured()` together to build a UseCase that "semantically selects the most relevant passages → produces a structured answer (with citations)".

> Scope reminder: **candidate documents are passed in by the caller** (where they come from and where they are stored is the user's concern); here we only rank in memory using cosine — no database, no vector store. What this skill is responsible for is exactly the two cloud AI calls `embed()` and `generate_structured()`.

```python
# schemas/qa.py — the desired structured-output shape
from pydantic import BaseModel


class Answer(BaseModel):
    answer: str
    used_sources: list[int]   # indices of the candidate passages actually cited
    confidence: float         # 0~1
```

```python
# utils/similarity.py — pure logic, depends on no SDK
def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    return dot / (na * nb) if na and nb else 0.0
```

```python
# use_cases/answer_with_context.py
from app.protocols.embedder import EmbedderProtocol
from app.protocols.llm import LLMProtocol
from app.schemas.qa import Answer
from app.utils.similarity import cosine


class AnswerWithContextUseCase:
    """Semantic passage selection + structured answering. Inject two ports: embedder to get vectors, llm to answer."""

    def __init__(
        self,
        llm: LLMProtocol,
        embedder: EmbedderProtocol,
        top_k: int = 3,
    ) -> None:
        self._llm = llm
        self._embedder = embedder
        self._top_k = top_k

    async def execute(self, question: str, documents: list[str]) -> Answer:
        # 1. Embed the question and all candidate passages in one call (only comparable under the same model)
        embedded = await self._embedder.embed([question, *documents])
        q_vec, doc_vecs = embedded.vectors[0], embedded.vectors[1:]

        # 2. In-memory cosine ranking, pick the top top_k (no DB)
        ranked = sorted(
            range(len(documents)),
            key=lambda i: cosine(q_vec, doc_vecs[i]),
            reverse=True,
        )[: self._top_k]

        # 3. Assemble the context (tag with indices so the model can return citations)
        context = "\n".join(f"[{i}] {documents[i]}" for i in ranked)
        prompt = (
            f"Answer the question based only on the following passages, and mark the indices of the passages actually cited in used_sources.\n\n"
            f"Passages:\n{context}\n\nQuestion: {question}"
        )

        # 4. Structured answering: get an Answer object directly (raises LLMParseError on parse failure)
        return await self._llm.generate_structured(prompt, schema=Answer)
```

DI injects two ports:

```python
@router.post("/answer")
async def answer(req: AskRequest, llm: LLMClientDep, embedder: EmbedderDep):
    use_case = AnswerWithContextUseCase(llm, embedder)
    return await use_case.execute(req.question, req.documents)
```

Caller:

```python
result: Answer = await use_case.execute(
    question="How many days is the return policy?",
    documents=[...],   # candidate passages; source/storage decided by the caller
)
result.answer          # structured answer
result.used_sources    # which passages the model actually cited
result.confidence
```

> This flow deliberately stops at "answering from candidate passages". Once you want to **persist passages, chunk them, and do vector retrieval across requests**, that is the concern of a separate RAG/database skill.
