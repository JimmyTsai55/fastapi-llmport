# fastapi-llmport

**English** | [繁體中文](README.zh-TW.md) | [简体中文](README.zh-CN.md)

> **One interface, any LLM provider.** Call OpenAI, Gemini, or Anthropic from FastAPI behind a single clean Protocol — and switch providers with one setting, without touching a line of your business logic.

A Clean Architecture (Hexagonal) guide for building the **cloud-AI integration layer** of a FastAPI app: chat, streaming (SSE), structured output, text embeddings, retries, and token/cost tracking — all behind swappable provider adapters. Your services depend on an abstraction, never on a vendor SDK, so you get zero lock-in and trivially mockable tests.

## Features

- **Provider-agnostic** — OpenAI / Gemini / Anthropic behind one `LLMProtocol`; chat and embeddings can even use different providers.
- **Streaming (SSE)** — uniform `stream()` across providers, wired to FastAPI `StreamingResponse`.
- **Structured output** — `generate_structured()` returns validated Pydantic objects (JSON mode / tool use per provider).
- **Text embeddings** — a separate `EmbedderProtocol` (no fake "not supported" methods).
- **Resilience & cost** — retry placement by layer, exponential backoff, and unified token/USD tracking.
- **Clean Architecture discipline** — strict layering, dependency injection, and a code-template reference.

## Installation

Pick **one** — the skill behaves the same once installed. Don't combine methods, or Claude Code loads two copies of the skill. Restart Claude Code afterward.

**A. Plugin marketplace (recommended)**

```
/plugin marketplace add JimmyTsai55/fastapi-llmport
/plugin install fastapi-llmport@jimmytsai55
```

**B. npx (one-liner)**

```bash
npx github:JimmyTsai55/fastapi-llmport            # global   (~/.claude/skills)
npx github:JimmyTsai55/fastapi-llmport --project  # this repo (./.claude/skills)
```

**C. Manual git clone**

```bash
git clone https://github.com/JimmyTsai55/fastapi-llmport /tmp/fastapi-llmport
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport ~/.claude/skills/fastapi-llmport
```

### Invoking

| Installed via | Command |
|---|---|
| A. Plugin marketplace | `/fastapi-llmport:fastapi-llmport` |
| B. npx / C. git clone | `/fastapi-llmport` |

Claude also picks the skill up automatically for FastAPI + LLM tasks.

### Updating

```
# A. Plugin marketplace
/plugin marketplace update jimmytsai55
/plugin update fastapi-llmport@jimmytsai55
```

```bash
# B. npx: re-run with --force to overwrite the installed copy
npx github:JimmyTsai55/fastapi-llmport --force

# C. git clone: pull, then copy the contents (note the trailing /.)
git -C /tmp/fastapi-llmport pull   # clone again if /tmp was cleared
cp -R /tmp/fastapi-llmport/skills/fastapi-llmport/. ~/.claude/skills/fastapi-llmport/
```

Restart Claude Code after updating.

## Requirements

Always install the **latest** of each (the floors below just ensure the APIs in the docs exist). See [requirements.txt](skills/fastapi-llmport/requirements.txt).

```
fastapi>=0.110   pydantic>=2.6   pydantic-settings>=2.2
openai>=1.50          # AsyncOpenAI, structured outputs, stream usage
google-genai>=1.0     # the NEW unified Google SDK — NOT the old `google-generativeai`
anthropic>=0.40       # AsyncAnthropic, streaming, tool use
```

## Quickstart

```python
# Your business logic depends only on the abstraction — never on a vendor SDK:
class AnalysisService:
    def __init__(self, client: LLMProtocol):
        self._client = client

    async def summarize(self, text: str) -> str:
        resp = await self._client.chat([LLMMessage(role="user", content=f"Summarize: {text}")])
        return resp.content

# Swap OpenAI <-> Gemini <-> Anthropic with one setting (e.g. LLM_PROVIDER=anthropic) — no code change.
```

Full walkthrough: start with [SKILL.md](skills/fastapi-llmport/SKILL.md), then [llm-integration.md](skills/fastapi-llmport/llm-integration.md).

## License

[MIT](LICENSE).

---

## 1. SKILL Document Overview

| Document | Topic | When to Reference |
|------|------|---------|
| `SKILL.md` | Clean Architecture core principles | All development work |
| `reference.md` | Detailed architecture explanation and improvement directions | Understanding the existing architecture, refactoring |
| `forms.md` | Code templates | Adding any code |
| `logging.md` | Logging specification | Adding logging, debugging |
| `lifespan.md` | Application lifecycle | Initialization, health checks |
| `error-handling.md` | Error handling and retries | Exception handling, API calls |
| `config.md` | Settings management | Adding configuration items |
| `concurrency.md` | Concurrency control | Batch processing, async |
| `llm-integration.md` | LLM integration, switching, streaming, structured output, retry placement | Calling LLMs, adding Providers |
| `streaming.md` | LLM streaming responses (StreamingResponse + SSE) | Real-time token-by-token output |
| `usage-tracking.md` | Token usage and cost tracking | Billing, budget guards, usage logging |

---

## 2. Choosing a SKILL by Feature Type

### 🆕 Adding an API Endpoint

**Scenario**: Adding a new REST API endpoint

**Reference docs**:
1. `SKILL.md` → Layered architecture principles
2. `forms.md` → API endpoint template (Section 6)
3. `error-handling.md` → Exception handling

**Steps**:
```
1. Define the Request/Response models in schemas/
2. Implement the business logic in services/ (or use an existing Service)
3. Register the dependency in api/v1/deps.py
4. Create the route file in api/v1/
5. Register the route in main.py
```

---

### 🔧 Adding a Service

**Scenario**: Adding a new business logic service

**Reference docs**:
1. `SKILL.md` → Dependency Inversion Principle
2. `forms.md` → Service template (Section 3)
3. `reference.md` → Service layer design patterns
4. `concurrency.md` → If there is batch processing

**Steps**:
```
1. Define the abstract interface in protocols/ (if needed)
2. Create the Service class in services/, inheriting from BaseService
3. Register dependency injection in api/v1/deps.py
4. The Service may depend only on Protocols, never directly referencing external SDKs
```

---

### 🔌 Adding an External Service Integration (Adapter)

**Scenario**: Integrating a new external API (e.g., a new LLM provider, a new database)

**Reference docs**:
1. `SKILL.md` → Dependency Inversion Principle
2. `forms.md` → Protocol template (Section 1), Adapter template (Section 2)
3. `reference.md` → Adapter pattern explanation
4. `error-handling.md` → External service error handling

**Steps**:
```
1. Define the abstract interface in protocols/
2. Implement the concrete Adapter in adapters/
3. The Adapter handles type conversion (SDK types ↔ abstract types)
4. Register the dependency in api/v1/deps.py
5. Add a client factory in core/clients.py (if needed)
```

---

### 🤖 Calling LLMs / Adding a Provider / Streaming

**Scenario**: Calling LLMs in FastAPI, switching providers, streaming or structured output

**Reference docs**:
1. `llm-integration.md` → Protocol, the three Adapters, provider switching, structured output, retry placement
2. `streaming.md` → Streaming responses (StreamingResponse + SSE) and frontend integration
3. `usage-tracking.md` → Token usage and cost tracking
4. `error-handling.md` → 429/5xx backoff retries

**Steps**:
```
1. The Service/UseCase depends only on LLMProtocol, never touching a concrete SDK
2. Add a Provider → implement the Adapter in adapters/ (generate/chat/stream/generate_structured)
3. Add a branch for that Provider in get_llm_client() in deps.py
4. Add provider/model/api_key and model_pricing in config.py
5. Wrap the UseCase's AsyncIterator with StreamingResponse for the streaming endpoint
6. Place retries in the Adapter layer (transient errors), using scripts/retry.py
```

---

### ⚙️ Adding a Configuration Item

**Scenario**: Adding an environment variable or service parameter

**Reference docs**:
1. `config.md` → Settings management specification
2. `SKILL.md` → Configuration injection principle

**Steps**:
```
1. Add a field to the Settings class in core/config.py
2. Follow the naming rule: <service>_<parameter>
3. Inject it into the Service in api/v1/deps.py
4. Update the .env.example file
```

---

### 🔄 Adding Batch Processing

**Scenario**: Need to process multiple items in parallel

**Reference docs**:
1. `concurrency.md` → Concurrency control specification
2. `forms.md` → process_batch in the Service template
3. `error-handling.md` → Retry mechanism

**Steps**:
```
1. Add a semaphore parameter to the method signature
2. Use asyncio.gather to execute in parallel
3. Add <service>_max_concurrent to the configuration
4. Choose an error-handling strategy (fail fast or fault-tolerant continue)
```

---

### 🏥 Adding a Health Check

**Scenario**: A new external service needs to be verified at startup

**Reference docs**:
1. `lifespan.md` → Health check framework
2. `error-handling.md` → Error state definitions

**Steps**:
```
1. Add a check_<service>() function in core/health.py
2. Return the standard format: {status, latency_ms, error}
3. Add the call in run_startup_checks()
4. Update the health check result output
```

---

### 🐛 Debugging and Logging

**Scenario**: Need to add logging or debugging info

**Reference docs**:
1. `logging.md` → Logging specification

**Key points**:
```python
import logging
logger = logging.getLogger(__name__)

# Use the appropriate level
logger.debug("Detailed debugging info")
logger.info("General flow info")
logger.warning("Warning")
logger.error("Error")
logger.exception("Error (with traceback)")
```

---

### 🚨 Handling a New Error Type

**Scenario**: Need to define a new exception class

**Reference docs**:
1. `error-handling.md` → Exception hierarchy
2. `forms.md` → Exception template (Section 8)

**Steps**:
```
1. Define the new exception class in exceptions/
2. Inherit from the appropriate base class (AppException or its subclasses)
3. Set status_code and message
4. If needed, register an exception_handler in main.py
5. Add the error message constant in exceptions/messages.py
```

---

## 3. Development Checklist

### Before Developing a New Feature

- [ ] Confirm which layer the feature belongs to (API / Service / Adapter)
- [ ] Read `SKILL.md` to confirm the architectural principles
- [ ] Check `forms.md` to find the corresponding code template

### During Development

- [ ] Does the Service depend only on Protocols?
- [ ] Is there any direct import of external SDK types? (There should not be)
- [ ] Is the configuration injected through the constructor?
- [ ] Does the logging follow the specification?

### After Development

- [ ] Does the dependency injection in `deps.py` need updating?
- [ ] Do any configuration items need to be added?
- [ ] Does a health check need to be added?
- [ ] Is the error handling complete?

---

## 4. Common Questions

### Q: Can a Service use `settings` directly?

**A**: Not recommended. You should read `settings` in `deps.py` and inject it into the Service through the constructor.

```python
# ❌ Not recommended
class MyService:
    def do_something(self):
        max_retries = settings.my_max_retries

# ✅ Recommended
class MyService:
    def __init__(self, max_retries: int):
        self._max_retries = max_retries
```

Reference: `config.md` Section 10

---

### Q: How do I decide whether to create a new Protocol?

**A**: When a Service needs to depend on an external service, you should create a Protocol.

**Protocol needed**:
- External API calls (LLM, database, HTTP)
- Functionality that may have multiple implementations
- Dependencies that need to be mocked in tests

**Protocol not needed**:
- Pure business logic computation
- Utility functions (utils)

Reference: `SKILL.md` Dependency Inversion Principle

---

### Q: Should asyncio.gather use return_exceptions=True?

**A**: It depends on the error-handling strategy.

- **Fail fast**: do not use it, let errors propagate upward
- **Fault-tolerant continue**: use it, collect all results

Reference: `concurrency.md` Section 8

---

### Q: How do I handle 429 Rate Limit errors?

**A**: Use exponential backoff retries.

```python
# Retry configuration
llm_retry_max_attempts: int = 3
llm_retry_base_delay: float = 2.0
llm_retry_max_delay: float = 60.0
```

Reference: `error-handling.md` Section 6

---

## 5. Quick Reference Table

| I want to... | Reference Doc | Key Section |
|----------|---------|---------|
| Create a new API | `forms.md` | Section 6 |
| Create a new Service | `forms.md` | Section 3 |
| Create a new Adapter | `forms.md` | Section 2 |
| Create a new Protocol | `forms.md` | Section 1 |
| Call LLMs / switch Provider | `llm-integration.md` | Sections 1, 2 |
| LLM streaming responses (SSE) | `streaming.md` | Section 3 |
| Structured output (JSON) | `llm-integration.md` | Section 7 |
| Token / cost tracking | `usage-tracking.md` | Sections 3, 5 |
| Which layer LLM retries go in | `llm-integration.md` | Section 8 |
| Text embeddings | `llm-integration.md` | Section 9 |
| Add configuration | `config.md` | Sections 2, 3 |
| Handle errors | `error-handling.md` | Sections 2, 3 |
| Implement retries | `error-handling.md` | Section 6 |
| Batch processing | `concurrency.md` | Section 5 |
| Add logging | `logging.md` | Section 4 |
| Health checks | `lifespan.md` | Section 3 |
| Understand the architecture | `reference.md` | Entire document |
