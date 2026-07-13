# Application Lifespan and Initialization

This document defines the application lifecycle management for the "cloud AI integration layer": validate the provider configuration cleanly at startup (fail fast), and close the async client at shutdown.

> Scope note: this skill is only responsible for "cleanly calling cloud AI providers". **Any initialization or teardown of databases / MongoDB / storage / prompt libraries / vector retrieval does NOT belong here.** lifespan only handles starting and stopping the "cloud AI client and provider configuration".

---

## 1. Lifespan Overview

### FastAPI Lifespan

```python
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

from fastapi import FastAPI


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # ===== Startup =====
    # Validate settings, (optionally) run health checks, create async client

    yield  # application is running

    # ===== Shutdown =====
    # Close async client

app = FastAPI(lifespan=lifespan)
```

The `@asynccontextmanager` lifespan splits startup / shutdown into the two halves around `yield`: before `yield` is startup, after `yield` is shutdown. This skeleton itself is provider-agnostic.

### Lifecycle Phases

```
┌─────────────────────────────────────────────────────────┐
│                    Application Lifespan                  │
├─────────────────────────────────────────────────────────┤
│  Startup Phase                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │ 1. Banner / startup info output                  │   │
│  │ 2. Logging configuration                         │   │
│  │ 3. Fail-fast: validate the current provider's    │   │
│  │    API key                                       │   │
│  │ 4. (optional) Provider connectivity health check │   │
│  │ 5. Log the ready message                         │   │
│  └─────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────┤
│  Running Phase                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │ • Handle HTTP Requests (calling cloud AI)       │   │
│  └─────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────┤
│  Shutdown Phase                                         │
│  ┌─────────────────────────────────────────────────┐   │
│  │ 1. Log Shutdown Message                         │   │
│  │ 2. Close async AI clients                       │   │
│  └─────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## 2. Startup Flow in Detail

### Complete Startup Sequence

```python
import logging

from app.core.config import settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    # 1. Output the startup banner / configuration info (plain print, not via logging)
    _print_startup_banner()
    _log_startup_config()

    # 2. Fail fast: a missing key raises immediately so the app cannot start
    _verify_api_keys()

    # 3. (optional) Run a lightweight connectivity check against the configured provider
    if settings.app_env != "local":  # e.g. only do it on cloud startup, to save local tokens
        results = await run_startup_health_checks()
        _print_health_check_table(results)

    logger.info("Application ready (chat=%s)", settings.llm_provider)

    yield  # application is running

    # ===== Shutdown =====
    logger.info("Application shutting down...")
    await _close_ai_clients(app)
    logger.info("Application shut down")
```

### Explanation of Each Step

#### Step 1: Banner and Startup Info

List only the fields that actually exist in config.md; do not print any prompt / DB / extraction related settings.

```python
def _log_startup_config() -> None:
    """Log the startup configuration info (use only fields that exist in config.md)"""
    print_section_header("Configuration")
    print_config_item("Environment", settings.app_env)        # APP_ENV
    print_config_item("Log Level", settings.log_level)        # LOG_LEVEL
    print_config_item("Chat Provider", settings.llm_provider)
    print_config_item("Chat Model", settings.active_model)
    print_config_item("Embedding Provider", settings.embedding_provider)
    print_config_item("Max Concurrent", settings.llm_max_concurrent)
```

> The banner uses plain `print()` while business logs use `logger`; for the rationale and level switching, see [logging.md](logging.md).

#### Step 2: Fail-fast Validation of API Keys

Confirm at startup that "the provider you are about to use" has a key, to avoid the first request coming in and hitting a 500. The simplest approach is to read `settings.active_api_key` — it raises `ValueError` on its own when the key is missing (see config.md Section 2).

```python
def _verify_api_keys() -> None:
    """Make startup fail (fail fast) on a missing key, rather than blowing up when a request arrives."""
    # chat provider: active_api_key raises ValueError when the key is missing
    _ = settings.active_api_key

    # embedding provider (only needed if you use embeddings; can differ from chat)
    embedding_key = {
        "openai": settings.openai_api_key,
        "gemini": settings.google_api_key,
    }[settings.embedding_provider]
    if embedding_key is None:
        raise ValueError(
            f"Missing API key for embedding provider: {settings.embedding_provider}"
        )
```

> Why use `active_api_key`: it consolidates "pick the key by provider, raise on a missing key" inside config's `@property`, so startup only needs to read it once to complete validation. Embedding has no corresponding property, so here we pick `openai_api_key` / `google_api_key` directly based on `embedding_provider` (Anthropic has no native embedding and is not among the `embedding_provider` options; see llm-integration.md Section 9).

#### Step 3: Optional Provider Health Check

Make one **extremely short** call against the configured provider to confirm the key is valid and the endpoint is reachable. **This is optional**: it actually hits the API and spends tokens / quota, so it is usually enabled only in cloud environments, or via an environment flag.

```python
async def run_startup_health_checks() -> dict[str, dict]:
    """Run one lightweight check each against the configured chat / embedding provider."""
    from app.api.v1.deps import get_llm_client, get_embedder

    results: dict[str, dict] = {}
    results["llm"] = await check_llm(get_llm_client())
    results["embedder"] = await check_embedder(get_embedder())
    return results
```

> The client called by the health check uses the same factories as service requests (`get_llm_client` / `get_embedder`, see [llm-integration.md](llm-integration.md) Section 4), ensuring that "what is checked" is exactly "what is actually used" — the same provider and model.

---

## 3. Health Check Framework

The targets being checked are "whether each configured LLM / Embedder provider is reachable"; it **does NOT check MongoDB / TCP / bucket**. Each check returns a uniform structure `{status, latency_ms, error}`.

### HealthStatus Enum

```python
from enum import Enum


class HealthStatus(str, Enum):
    OK = "ok"          # normal
    ERROR = "error"    # error
```

### LLM Provider Check

```python
import time

from app.protocols.llm import LLMConfig, LLMProtocol


async def check_llm(client: LLMProtocol) -> dict:
    """
    Make one extremely short generate against the current chat provider to verify reachability.

    Note: this actually spends tokens, so it is an optional check.
    Returns: {"status", "latency_ms", "error"}
    """
    start = time.monotonic()
    try:
        await client.generate("ping", config=LLMConfig(max_tokens=1))
        return {
            "status": HealthStatus.OK,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": None,
        }
    except Exception as e:
        return {
            "status": HealthStatus.ERROR,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": str(e),
        }
```

### Embedder Provider Check

```python
from app.protocols.embedder import EmbedderProtocol


async def check_embedder(embedder: EmbedderProtocol) -> dict:
    """
    Make one minimal embed against the current embedding provider to verify reachability.

    Returns: {"status", "latency_ms", "error"}
    """
    start = time.monotonic()
    try:
        await embedder.embed(["ping"])
        return {
            "status": HealthStatus.OK,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": None,
        }
    except Exception as e:
        return {
            "status": HealthStatus.ERROR,
            "latency_ms": int((time.monotonic() - start) * 1000),
            "error": str(e),
        }
```

> Instead of an actual call, you could also use a more quota-friendly approach (e.g. some SDKs' `models.list()`); the point is to verify only "reachability / key validity" and avoid heavy token consumption at startup.

### Failure Strategies

```python
# Strategy 1: warn but continue startup (transient issues should not block the service)
if any(r["status"] == HealthStatus.ERROR for r in results.values()):
    logger.warning("Some provider health checks failed; the service may be degraded")

# Strategy 2: abort startup if a critical provider fails
if results["llm"]["status"] == HealthStatus.ERROR:
    raise RuntimeError("Chat provider is unreachable; the application cannot start")
```

---

## 4. Graceful Shutdown

The shutdown phase does only one thing: close the **async AI client** created during startup / DI, releasing the underlying HTTP connections. **There is no database / MongoDB shutdown of any kind.**

```python
logger.info("Application shutting down...")

# Close the async client (depending on which clients are actually held)
await _close_ai_clients(app)

logger.info("Application shut down")
```

### Closing Each Provider's Client

How different SDKs are closed:

| Provider | How to Close |
|----------|---------|
| OpenAI | `await openai_client.close()` (`AsyncOpenAI`) |
| Anthropic | `await anthropic_client.close()` (`AsyncAnthropic`) |
| Gemini | Depends on the SDK; `google-genai`'s client usually needs no explicit close, only releasing when it holds `aio` connection resources |

```python
async def _close_ai_clients(app: FastAPI) -> None:
    """Close the async clients created at startup. Close only those actually held."""
    openai_client = getattr(app.state, "openai_client", None)
    if openai_client is not None:
        await openai_client.close()

    anthropic_client = getattr(app.state, "anthropic_client", None)
    if anthropic_client is not None:
        await anthropic_client.close()

    # Gemini (google-genai) usually needs no explicit close; if it holds aio resources, release per the SDK
```

> If your factory in `deps.py` "creates a new client per request" (see llm-integration.md Section 4), those short-lived clients are reclaimed by their own lifecycle; lifespan is only responsible for closing the long-lived clients "created at startup and placed in `app.state` for sharing". Pick one of the two strategies, do not mix them.

---

## 5. Best Practices

### 1. Fail Fast Beats Delayed Explosions

Validating the key at startup with `settings.active_api_key` — letting the process fail to start on a missing key — makes problems easier to catch during deployment than returning a 500 only on the first request.

### 2. Health Checks Are Optional and Cost Quota

Only an actual call to the provider can confirm "key valid + endpoint reachable", but it consumes tokens / quota. Use `app_env` or an environment flag to enable it only when needed (e.g. a readiness probe for cloud deployments).

### 3. Reference Only Fields That Actually Exist in config.md

The startup banner and checks should only read `llm_provider` / `embedding_provider` / `active_model` / `active_api_key` / `llm_max_concurrent` / `app_env` / `log_level` and the like. **Do not reference any non-existent legacy fields such as prompt / model_name / max_concurrent.**

### 4. Shutdown Closes Only the Client, Not the DB

There is no database within this skill's scope; shutdown only does `await client.close()`. If you connect a DB in the future, that is the responsibility of another skill / layer and is not written here.

### 5. The Client Used for Checks = the Client Used for Serving

Health checks obtain the client via `get_llm_client` / `get_embedder`, ensuring the provider / model being checked is exactly the one used in production.

---

## 6. Relationship to Other Specs

| Document | Relationship |
|------|------|
| [config.md](config.md) | Provides fields such as `llm_provider` / `embedding_provider` / `active_model` / `active_api_key` / `openai_api_key`; the startup fail-fast and banner may only reference fields defined here |
| [llm-integration.md](llm-integration.md) | Defines `LLMProtocol` / `EmbedderProtocol` and the `get_llm_client` / `get_embedder` factories; both the health check and the client to close come from here |
| [logging.md](logging.md) | Specifies the division of labor between the banner (plain print) and business logs (logger), plus log format and level switching for local / cloud |
| [error-handling.md](error-handling.md) | The exceptions raised on health check and startup failure, and the determination of retryable / non-retryable provider errors |
