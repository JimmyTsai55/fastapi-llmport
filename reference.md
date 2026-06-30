# Architecture Reference

This document explains the project's architectural design principles and directions for improvement in detail.

---

## 1. Directory Structure

```
app/
├── api/                    # API layer - HTTP endpoints
│   └── v1/
│       ├── deps.py         # Dependency injection container
│       └── <domain>.py     # API routes
├── use_cases/              # Use Case layer - orchestrates multiple Services (optional)
│   └── <action>_<domain>.py
├── services/               # Service layer - business logic
│   ├── base.py             # Service base class
│   └── <domain>.py         # Domain service
├── protocols/              # Protocol layer - abstract interfaces
│   ├── llm.py              # LLMProtocol (chat completion)
│   └── embedder.py         # EmbedderProtocol (text embedding)
├── adapters/               # Adapter layer - external service integration
│   └── <provider>.py       # SDK adapter
├── core/                   # Core layer - infrastructure
│   ├── config.py           # Configuration management
│   ├── clients.py          # Client factory
│   └── logging_config.py   # Logging configuration
├── schemas/                # Data models
│   └── <domain>.py         # Pydantic Models
├── exceptions/             # Exception handling
│   ├── base.py             # Base exceptions
│   └── messages.py         # Error message constants
└── utils/                  # Utility functions
    └── <category>.py       # Helper functions
```

---

## 2. Layered Architecture

### Dependency Direction Diagram

```
                    ┌─────────────┐
                    │   API layer │
                    └──────┬──────┘
                           │ depends on
                           ▼
                    ┌─────────────┐
                    │  Use Case   │  (optional)
                    └──────┬──────┘
                           │ depends on
                           ▼
         ┌─────────────────┼─────────────────┐
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────┐   ┌─────────────┐   ┌─────────────┐
│   Service   │   │  Protocol   │   │   Schemas   │
└──────┬──────┘   └─────────────┘   └─────────────┘
       │                 ▲
       │ depends on      │ implements
       ▼                 │
┌─────────────┐   ┌──────┴──────┐
│  Protocol   │◄──│   Adapter   │
└─────────────┘   └─────────────┘
                         │
                         │ depends on
                         ▼
                  ┌─────────────┐
                  │External SDK │
                  └─────────────┘
```

### Responsibilities of Each Layer

| Layer | Directory | Responsibility | May Depend On |
|------|------|------|--------|
| API | `api/` | HTTP endpoints, request validation | Use Case, Service, Schemas |
| Use Case | `use_cases/` | Orchestrate multiple Services | Service, Protocol |
| Service | `services/` | Single business logic | Protocol, Schemas |
| Protocol | `protocols/` | Define abstract interfaces | None |
| Adapter | `adapters/` | Implement Protocols | External SDK |
| Core | `core/` | Configuration, client factory | External SDK |
| Schemas | `schemas/` | Data model definitions | None |

---

## 3. Design Patterns

### 1. Dependency Inversion Principle (DIP)

**Correct approach**: The Service depends only on the Protocol (such as `LLMProtocol`)

```python
# services/analysis.py
from app.protocols.llm import LLMProtocol


class AnalysisService:
    def __init__(self, client: LLMProtocol):
        self._client = client  # depends on the abstraction, unaware whether it is OpenAI/Gemini/Anthropic
```

**Incorrect approach**: The Service references the external SDK directly

```python
# ❌ Incorrect
from openai import AsyncOpenAI

class AnalysisService:
    def do_something(self):
        client = AsyncOpenAI(...)  # coupled to a concrete SDK
```

### 2. Adapter Pattern

Wrap the external SDK into a unified `LLMProtocol` (for all three implementations, see [llm-integration.md](llm-integration.md)):

```python
# adapters/openai_adapter.py
class OpenAIAdapter:
    def __init__(self, client: AsyncOpenAI, model: str) -> None:
        self._client = client
        self._model = model

    async def chat(self, messages, config=None) -> LLMResponse:
        # Convert to SDK format → call the SDK → convert back to the abstract format
        sdk_messages = self._to_sdk_messages(messages)
        response = await self._client.chat.completions.create(...)
        return LLMResponse(content=..., model=..., usage=...)
```

### 3. Dependency Injection

Use the FastAPI Depends mechanism:

```python
# api/v1/deps.py (for the complete factory, see llm-integration.md Section 4)
def get_llm_client() -> LLMProtocol:
    # Return the corresponding Adapter based on settings.llm_provider
    ...

LLMClientDep = Annotated[LLMProtocol, Depends(get_llm_client)]

def get_analysis_service(client: LLMClientDep) -> AnalysisService:
    return AnalysisService(client=client)
```

---

## 4. Directions for Architectural Improvement

### Improvement 1: Strong Typing for the Protocol (already applied in this skill)

**Principle**: Do not use `Any` in the Protocol; define abstract Config and Response types.

This skill's `LLMProtocol` is already a strongly typed example (`LLMConfig` / `LLMResponse` / `LLMUsage`, see llm-integration.md Section 2):

```python
# protocols/llm.py (excerpt)
@dataclass(frozen=True)
class LLMConfig:
    temperature: float = 0.7
    max_tokens: int | None = None

@dataclass(frozen=True)
class LLMResponse:
    content: str
    model: str
    usage: LLMUsage | None = None

class LLMProtocol(Protocol):
    async def chat(self, messages: list[LLMMessage], config: LLMConfig | None = None) -> LLMResponse:
        ...
```

> When you add other ports of your own, apply the same strong-typing principle; do not let `Any` leak into the Service.

### Improvement 2: Add a Use Case Layer

**Problem**: API endpoints contain too much flow-control logic

**Solution**: Create a Use Case layer to orchestrate multiple Services

```python
# use_cases/process.py
class ProcessUseCase:
    def __init__(
        self,
        service_a: ServiceA,
        service_b: ServiceB,
    ):
        self._service_a = service_a
        self._service_b = service_b

    async def execute(self, request: Request) -> Response:
        # 1. Pre-processing
        data = await self._service_a.process(request)
        # 2. Main processing
        result = await self._service_b.analyze(data)
        # 3. Assemble the response
        return self._build_response(result)
```

### Improvement 3: Configuration Injection

**Problem**: The Service references the global `settings` directly

**Solution**: Inject the Config through the constructor

```python
# services/some_service.py
class SomeService:
    def __init__(
        self,
        client: LLMProtocol,
        config: ServiceConfig,  # inject the configuration
    ):
        self._client = client
        self._config = config

    async def process(self, ...):
        max_retries = self._config.max_retries  # use the injected configuration
```

### Improvement 4: Unified Exception Handling

**Problem**: Exception Handlers are scattered

**Solution**: Manage Exception Handlers centrally

```python
# exceptions/handlers.py
def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ValidationError)
    async def validation_handler(request, exc):
        return JSONResponse(status_code=400, content=exc.to_dict())

    @app.exception_handler(NotFoundError)
    async def not_found_handler(request, exc):
        return JSONResponse(status_code=404, content=exc.to_dict())

    @app.exception_handler(ExternalServiceError)
    async def external_handler(request, exc):
        return JSONResponse(status_code=502, content=exc.to_dict())
```

---

## 5. Improvement Priorities

| Priority | Improvement Item | Scope of Impact | Description |
|--------|----------|----------|------|
| P0 | Decouple Service from Infrastructure | Global | Eliminate SDK type leakage |
| P0 | Add a Use Case layer | API + Service | Separate flow control |
| P1 | Strong typing for the Protocol | Protocol + Adapter | Improve type safety |
| P1 | Configuration injection | Service + Tests | Improve testability |
| P2 | Unified exception handling | API + Exception | Improve error responses |
| P2 | Strengthen the Domain Model | Schemas | Encapsulate business behavior |

---

## 6. Key Rules

1. **The arrow direction is the dependency direction**
2. **The Service may depend only on the Protocol**, not on the Adapter
3. **The Adapter implements the Protocol** and depends on the external SDK
4. **External SDK types must not leak into the Service layer**
5. **Configuration is injected through the constructor**, not by directly referencing global variables
