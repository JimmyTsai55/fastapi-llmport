# Configuration Management Spec

This document defines the project's configuration management strategy and configuration items. Settings are the single source of truth for "SDK selection" and "call behavior", but **the Service does NOT read global `settings` directly; they are always read by `deps.py` and injected via the constructor**.

> Same `Settings` as in [llm-integration.md](llm-integration.md); this document adds environment variables, the injection pattern, and best practices.

---

## 1. Configuration Management Architecture

### Core Module

```
app/core/config.py
├── Settings              # Pydantic Settings class
├── settings              # global settings instance (read only in deps.py / factories)
└── derived properties    # @property methods
```

### Technology Choice

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """
    Advantages of using Pydantic Settings:
    1. Reads automatically from environment variables
    2. Type validation
    3. Default-value support
    4. IDE autocompletion
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore undefined environment variables
    )
```

---

## 2. LLM Provider Settings (Core)

SDK selection is driven by settings: `llm_provider` decides which provider chat uses, and `embedding_provider` decides which provider embeddings use (the two are independent).

```python
from typing import Literal


class Settings(BaseSettings):
    # --- Chat / completion Provider ---
    llm_provider: Literal["openai", "gemini", "anthropic"] = "openai"
    openai_model: str = "gpt-4o"
    gemini_model: str = "gemini-2.0-flash"
    anthropic_model: str = "claude-sonnet-4-20250514"

    # --- Embedding (independent of chat; Anthropic has no native embedding) ---
    embedding_provider: Literal["openai", "gemini"] = "openai"
    openai_embedding_model: str = "text-embedding-3-small"
    gemini_embedding_model: str = "text-embedding-004"

    # --- API Keys (read from environment variables) ---
    openai_api_key: str | None = None
    google_api_key: str | None = None
    anthropic_api_key: str | None = None

    @property
    def active_model(self) -> str:
        """The model name of the current chat Provider"""
        return {
            "openai": self.openai_model,
            "gemini": self.gemini_model,
            "anthropic": self.anthropic_model,
        }[self.llm_provider]

    @property
    def active_api_key(self) -> str:
        """The API Key of the current chat Provider (raises if missing)"""
        key = {
            "openai": self.openai_api_key,
            "gemini": self.google_api_key,
            "anthropic": self.anthropic_api_key,
        }[self.llm_provider]
        if not key:
            raise ValueError(f"Missing API key for {self.llm_provider}")
        return key
```

> When adding a new Provider: add `<provider>_model` and `<provider>_api_key` here, update the two `@property` methods, then add a branch to the factory in `deps.py` (see [llm-integration.md](llm-integration.md) Sections 1 and 4).

---

## 3. Call Behavior Settings (Retry / Concurrency)

These are the "how to call" parameters; they **are injected into the Adapter / Service and are not read from global settings inside the Service**.

```python
class Settings(BaseSettings):
    # Retry (applied at the Adapter layer, see error-handling.md / llm-integration.md Section 8)
    llm_retry_max_attempts: int = 3
    llm_retry_base_delay: float = 2.0
    llm_retry_max_delay: float = 60.0

    # Concurrency cap (for batch processing, see concurrency.md)
    llm_max_concurrent: int = 5
```

---

## 4. Environment Variable Mapping

### Direct Mapping

```python
# Field name = environment variable name (uppercase)
app_env: str = "local"   # maps to APP_ENV
log_level: str = "INFO"  # maps to LOG_LEVEL
openai_api_key: str | None = None  # maps to OPENAI_API_KEY
```

### Custom Mapping (validation_alias)

When the environment variable name differs from the field name, use `validation_alias`:

```python
from pydantic import Field

class Settings(BaseSettings):
    # The field is named google_api_key, but the environment variable should be GEMINI_API_KEY
    google_api_key: str | None = Field(default=None, validation_alias="GEMINI_API_KEY")
```

### Mapping Table

| Field Name | Environment Variable | Description |
|---------|---------|------|
| llm_provider | LLM_PROVIDER | chat provider |
| embedding_provider | EMBEDDING_PROVIDER | embedding provider |
| openai_api_key | OPENAI_API_KEY | OpenAI key |
| google_api_key | GOOGLE_API_KEY | Gemini key |
| anthropic_api_key | ANTHROPIC_API_KEY | Anthropic key |
| app_env | APP_ENV | application environment |
| log_level | LOG_LEVEL | log level |

---

## 5. Application Environment Settings

### APP_ENV

```python
class Settings(BaseSettings):
    app_env: str = "local"  # local | cloud
```

### Environment Differences

| Setting | local | cloud |
|--------|-------|-------|
| Logging format | Colorlog (colored) | JSON (compatible with cloud logging systems) |
| Key source | `.env` file | Secret Manager / environment variable injection |

### Usage

```python
if settings.app_env == "local":
    setup_colorlog()       # local: colored
else:
    setup_json_logging()   # cloud: JSON
```

> For logging format and level combinations, see [logging.md](logging.md).

---

## 6. Settings Injection Pattern (the Most Important Discipline)

**Service / UseCase do NOT read global `settings`**; they are read in `deps.py` and injected via the constructor. This makes the Service unit-testable and decoupled from global state.

### Service Side: Only Receive Injected Values

```python
from app.core.retry import RetryConfig
from app.protocols.llm import LLMProtocol


# ✅ Recommended: inject via the constructor
class AnalysisService:
    def __init__(
        self,
        client: LLMProtocol,
        model: str,
        max_concurrent: int,
        retry: RetryConfig,
    ) -> None:
        self._client = client
        self._model = model
        self._max_concurrent = max_concurrent
        self._retry = retry


# ❌ Avoid: reading global settings directly inside the Service
class AnalysisService:
    def do_something(self):
        max_concurrent = settings.llm_max_concurrent  # not recommended: couples to global state, hard to test
```

### Deps Side: Read settings, Assemble and Inject

```python
# app/api/v1/deps.py
from app.core.config import settings
from app.core.retry import RetryConfig


def get_analysis_service(client: LLMClientDep) -> AnalysisService:
    """Read settings at the Depends layer and inject into the Service. Constructor parameters map one-to-one with the injected values."""
    return AnalysisService(
        client=client,
        model=settings.active_model,
        max_concurrent=settings.llm_max_concurrent,
        retry=RetryConfig(
            max_attempts=settings.llm_retry_max_attempts,
            base_delay=settings.llm_retry_base_delay,
            max_delay=settings.llm_retry_max_delay,
        ),
    )
```

---

## 7. Environment Variable Files

### Local Development (.env)

```env
# Application
APP_ENV=local
LOG_LEVEL=INFO

# Providers (chat and embedding can be different)
LLM_PROVIDER=openai
EMBEDDING_PROVIDER=openai

# Models (optional, have defaults)
OPENAI_MODEL=gpt-4o
GEMINI_MODEL=gemini-2.0-flash
ANTHROPIC_MODEL=claude-sonnet-4-20250514

# API Keys (only fill in the ones you will use)
OPENAI_API_KEY=sk-...
GOOGLE_API_KEY=...
ANTHROPIC_API_KEY=...

# Call behavior
LLM_RETRY_MAX_ATTEMPTS=3
LLM_MAX_CONCURRENT=5
```

### Production

```yaml
# Keys are injected via Secret Manager, not written into the file
APP_ENV: "cloud"
LOG_LEVEL: "INFO"
LLM_PROVIDER: "anthropic"
EMBEDDING_PROVIDER: "openai"      # chat uses Claude, embeddings use OpenAI
ANTHROPIC_API_KEY: "${ANTHROPIC_API_KEY_SECRET}"
OPENAI_API_KEY: "${OPENAI_API_KEY_SECRET}"
```

---

## 8. Best Practices

### 1. Separate Provider from Behavior

```python
# Provider selection
llm_provider: Literal["openai", "gemini", "anthropic"] = "openai"
# Call behavior (independent of the provider)
llm_retry_max_attempts: int = 3
```

### 2. Use @property to Consolidate Derived Logic

`active_model` / `active_api_key` concentrate "pick the value by provider" in one place, so callers don't each have to write if/else.

### 3. Set Reasonable, Developer-Friendly Defaults

```python
app_env: str = "local"
log_level: str = "INFO"
llm_provider: Literal[...] = "openai"
```

### 4. Read settings at the deps Layer, Not Inside the Service

```python
# ✅ deps.py
def get_service(client: LLMClientDep) -> Service:
    return Service(client=client, model=settings.active_model)

# ❌ Inside the Service
class Service:
    def __init__(self):
        self.model = settings.active_model  # avoid: couples to global state, hard to test
```

### 5. Keys Come Only from Environment Variables, Never Written into Code or Version Control

`.env` must be in `.gitignore`; production injects via Secret Manager.
