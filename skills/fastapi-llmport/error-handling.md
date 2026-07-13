# Error Handling and Retry Mechanisms

This document defines the project's exception handling hierarchy and retry strategy.

---

## 1. Exception Hierarchy

### Class Inheritance Diagram

```
Exception
└── AppException (base)
    ├── ValidationError (400)
    ├── NotFoundError (404)
    ├── PermissionDeniedError (403)
    │   └── ProviderPermissionDeniedError
    ├── ExternalServiceError (502)
    ├── LLMParseError (502)
    └── LLMEmptyResponseError (502)
```

### Base Exception Class

```python
# app/exceptions/base.py

class AppException(Exception):
    """Base application exception"""

    status_code: int = 500
    message: str = "Internal Server Error"

    def __init__(
        self,
        message: str | None = None,
        details: dict | None = None,
    ) -> None:
        self.message = message or self.__class__.message
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict:
        """Serialize into the API response format"""
        return {
            "status_code": self.status_code,
            "error": self.__class__.__name__,
            "message": self.message,
            "details": self.details,
        }
```

---

## 2. Exception Class Definitions

### ValidationError (400)

```python
class ValidationError(AppException):
    """
    Input validation failed

    Use cases:
    - Malformed request parameters
    - Missing required fields
    - Value out of allowed range
    """
    status_code = 400
    message = "Validation Error"
```

### NotFoundError (404)

```python
class NotFoundError(AppException):
    """
    Resource does not exist

    Use cases:
    - Prompt file does not exist
    - Rules file does not exist
    - Invalid item code specified
    """
    status_code = 404
    message = "Resource Not Found"
```

### PermissionDeniedError (403)

```python
class PermissionDeniedError(AppException):
    """
    Insufficient permission

    Use cases:
    - Insufficient cloud AI provider API permission (401 / 403)
    """
    status_code = 403
    message = "Permission Denied"


class ProviderPermissionDeniedError(PermissionDeniedError):
    """
    Insufficient cloud AI provider permission

    Common causes:
    - Invalid or expired API key
    - Account not enabled for the model / capability
    """
    message = "AI Provider Permission Denied"
```

### ExternalServiceError (502)

```python
class ExternalServiceError(AppException):
    """
    External service call failed

    Use cases:
    - LLM API call failed
    - Embedding API call failed
    - Other external HTTP requests failed
    """
    status_code = 502
    message = "External Service Error"
```

### LLMEmptyResponseError (502)

```python
class LLMEmptyResponseError(AppException):
    """
    LLM returned an empty response

    Common causes:
    - Content filtered by safety review
    - Model unable to generate a valid response
    - Truncation due to token limits
    """
    status_code = 502
    message = "LLM returned empty response"


class LLMParseError(AppException):
    """
    LLM structured-output parsing failed

    Raised by generate_structured() when the response does not match the schema,
    defined in app/exceptions/llm.py (see llm-integration.md Section 7).
    """
    status_code = 502
    message = "Failed to parse structured LLM output"
```

---

## 3. Exception Conversion Utilities

### Provider Permission (401/403) Error Detection

```python
def raise_permission_denied_if_403(exc: Exception) -> None:
    """
    Detect and convert AI provider permission errors (401 / 403)

    Usage:
        try:
            result = await call_provider_api()
        except Exception as e:
            raise_permission_denied_if_403(e)
            raise  # If not a permission error, re-raise the original error
    """
    error_str = str(exc).lower()

    if "403" in error_str or "401" in error_str or "permission" in error_str:
        raise ProviderPermissionDeniedError(
            message=f"Insufficient AI provider permission: {exc}",
            details={"original_error": str(exc)},
        )
```

> Each SDK actually has dedicated permission exception types (such as OpenAI/Anthropic's `PermissionDeniedError` and `AuthenticationError`); checking with `isinstance` in the Adapter layer is more reliable than string matching. The above is a provider-agnostic fallback.

### Unified Exception Conversion

```python
def convert_to_app_exception(
    exc: Exception,
    message: str | None = None,
    details: dict | None = None,
) -> AppException:
    """
    Convert any exception into an AppException

    Conversion logic:
    1. If it is already an AppException, return it directly
    2. Check whether it is a cloud-service 403 error
    3. Otherwise convert into ExternalServiceError

    Usage:
        try:
            result = await external_call()
        except Exception as e:
            raise convert_to_app_exception(e, "Operation failed")
    """
    # Already an AppException
    if isinstance(exc, AppException):
        return exc

    # Check for cloud-service 403
    try:
        raise_permission_denied_if_403(exc)
    except AppException as app_exc:
        return app_exc

    # Otherwise
    return ExternalServiceError(
        message=message or str(exc),
        details=details or {"original_error": str(exc)},
    )
```

---

## 4. Error Message Management

### Message Constants Module

```python
# app/exceptions/messages.py

class APIErrorMessages:
    """API-layer error messages"""
    INVALID_REQUEST = "Invalid request format"
    MISSING_REQUIRED_FIELD = "Missing required field: {field}"
    INVALID_FIELD_VALUE = "Invalid value for field: {field}"


class LLMErrorMessages:
    """LLM call error messages"""
    EMPTY_RESPONSE = "LLM returned empty response"
    PARSE_ERROR = "Failed to parse LLM response: {error}"
    RATE_LIMIT = "Rate limit exceeded, retrying..."
    TIMEOUT = "LLM request timed out after {timeout}s"


class LLMDebugMessages:
    """LLM debug messages"""
    REQUEST_START = "Sending request to LLM: {model}"
    REQUEST_SUCCESS = "LLM request completed in {elapsed:.2f}s"
    RETRY_ATTEMPT = "Retry attempt {attempt}/{max_attempts}"


class ConfigErrorMessages:
    """Configuration error messages"""
    MISSING_ENV = "Missing required environment variable: {var}"
    MISSING_API_KEY = "Missing API key for provider: {provider}"


class PermissionErrorMessages:
    """Permission-related error messages"""
    PROVIDER = "AI provider permission denied: {detail}"
```

### Usage

```python
from app.exceptions.messages import LLMErrorMessages

# Use the template
raise ExternalServiceError(
    message=LLMErrorMessages.PARSE_ERROR.format(error=str(e))
)
```

---

## 5. Global Exception Handling

### FastAPI Exception Handler

```python
# app/main.py

@app.exception_handler(AppException)
async def app_exception_handler(
    request: Request,
    exc: AppException
) -> JSONResponse:
    """
    Handle all AppException and its subclasses

    Response format:
    {
        "status_code": 400,
        "error": "ValidationError",
        "message": "Invalid request",
        "details": {...}
    }
    """
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_dict(),
    )


@app.exception_handler(Exception)
async def generic_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """
    Handle unexpected exceptions

    Note: production environments should not expose detailed error messages
    """
    logger.exception(f"Unhandled exception: {exc}")

    return JSONResponse(
        status_code=500,
        content={
            "status_code": 500,
            "error": "InternalServerError",
            "message": "An unexpected error occurred",
        },
    )
```

---

## 6. Retry Mechanism

> **Which layer?** Retries belong in the layer "closest to the source of failure": SDK transient errors (429/5xx/timeout) go in the **Adapter layer**, while business-level re-runs go in the **UseCase layer**. For the full specification and a comparison of retryable exceptions across the three SDKs, see [llm-integration.md](llm-integration.md) Section 8.
>
> **Reusable implementation**: The formula in this section is packaged in `scripts/retry.py` (the `retry_with_backoff` / `RetryConfig` / `RetryableOperation` decorators). New code should reuse it first rather than each Adapter writing its own copy.

### Applicable Scenarios

| Error Type | Retry? | Reason |
|---------|---------|------|
| 429 Rate Limit | ✓ | Transient limit, recoverable after waiting |
| 503 Service Unavailable | ✓ | Transient unavailability |
| 403 Permission Denied | ✗ | Permission issues do not recover automatically |
| 400 Bad Request | ✗ | The request itself is faulty |
| 500 Internal Error | △ | Depends; may be transient |

### 429 Error Detection

```python
def _is_rate_limit_error(error: Exception) -> bool:
    """
    Detect whether this is a rate-limit error

    Detection conditions:
    - Error message contains "429"
    - Error message contains "RESOURCE_EXHAUSTED"
    """
    error_str = str(error).lower()
    return "429" in error_str or "resource_exhausted" in error_str
```

### Exponential Backoff Retry (placed in the Adapter layer)

Retry wraps "the Adapter's call to the SDK", and **not** the Service knowing about the SDK. Reuse `retry_with_backoff` from `scripts/retry.py` directly (same formula as below):

```python
# adapters/openai_adapter.py (excerpt)
from app.core.retry import RetryConfig, retry_with_backoff


class OpenAIAdapter:
    def __init__(self, client, model, retry: RetryConfig | None = None):
        self._client = client
        self._model = model
        self._retry = retry or RetryConfig()  # injected via deps, see config.md Section 6

    async def chat(self, messages, config=None):
        config = config or LLMConfig()

        async def _call():
            return await self._client.chat.completions.create(
                model=self._model,
                messages=self._to_sdk_messages(messages),
                temperature=config.temperature,
            )

        # Only retry transient errors; anything other than 429/5xx/timeout (e.g. 401/403) is raised directly
        response = await retry_with_backoff(
            _call,
            config=self._retry,
            retryable_patterns=["429", "rate_limit", "overloaded", "503", "timeout"],
            context=f"openai:{self._model}",
        )
        # ...assemble LLMResponse (same as llm-integration.md Section 2)
```

> `retry_with_backoff` internally handles "raise non-retryable errors directly, propagate the final failure upward, and exponential backoff + jitter". Permission errors (401/403) are not in `retryable_patterns`, so they are naturally not retried. For a comparison of retryable/non-retryable exceptions across the three SDKs, see [llm-integration.md](llm-integration.md) Section 8.

### Retry Configuration (injected, not read from globals in the Service)

```python
# app/core/config.py
class Settings(BaseSettings):
    llm_retry_max_attempts: int = 3
    llm_retry_base_delay: float = 2.0
    llm_retry_max_delay: float = 60.0
```

```python
# app/api/v1/deps.py — in the factory, assemble the settings into a RetryConfig and inject it into the Adapter
from app.core.retry import RetryConfig

retry = RetryConfig(
    max_attempts=settings.llm_retry_max_attempts,
    base_delay=settings.llm_retry_base_delay,
    max_delay=settings.llm_retry_max_delay,
)
```

### Delay Calculation Formula

```
delay = min(base_delay * 2^(attempt-1), max_delay) + jitter

attempt=1: min(2 * 1, 60) = 2s   + jitter
attempt=2: min(2 * 2, 60) = 4s   + jitter
attempt=3: min(2 * 4, 60) = 8s   + jitter
attempt=4: min(2 * 8, 60) = 16s  + jitter
attempt=5: min(2 * 16, 60) = 32s + jitter
attempt=6: min(2 * 32, 60) = 60s + jitter (capped)
```

---

## 7. Service-Layer Error Handling

### Standard Pattern

```python
class SomeService(BaseService):
    async def process(self, input_data: Any) -> Result:
        try:
            # Business logic
            result = await self._do_work(input_data)
            return result

        except AppException:
            # Already an application exception, re-raise directly
            raise

        except Exception as e:
            # Convert into an application exception
            logger.exception(f"Processing failed: {e}")
            raise convert_to_app_exception(
                e,
                message=f"Error while processing {input_data}",
            )
```

### JSON Parsing Error Handling

> When you can use `generate_structured()` (see [llm-integration.md](llm-integration.md) Section 7), prefer it; the following is a fallback for manual parsing where you need to strip the markdown code block yourself.

```python
@staticmethod
def _parse_json_response(response_text: str) -> dict[str, Any]:
    """
    Parse the JSON from the LLM response

    Handles common issues:
    - Markdown code block wrapping
    - Leading/trailing whitespace
    - Invalid JSON
    """
    text = response_text.strip()

    # Remove markdown code block
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]

    try:
        return json.loads(text.strip())
    except json.JSONDecodeError as e:
        raise ValidationError(
            message=LLMErrorMessages.PARSE_ERROR.format(error=str(e)),
            details={"raw_response": response_text[:500]},
        )
```

---

## 8. Best Practices

### 1. Use Specific Exception Classes

```python
# Recommended: use a specific class
raise NotFoundError(f"Prompt not found: {item_code}")

# Avoid: using a generic exception
raise Exception("Not found")
```

### 2. Include Useful details

```python
raise ValidationError(
    message="Invalid request",
    details={
        "field": "image_uri",
        "value": uri,
        "reason": "Invalid GCS URI format",
    }
)
```

### 3. Log Exceptions Without Duplication

```python
try:
    result = await operation()
except AppException:
    # No need to log, the upper layer will handle it
    raise
except Exception as e:
    # Log only at the point of conversion
    logger.exception(f"Unexpected error: {e}")
    raise convert_to_app_exception(e)
```

### 4. Distinguish Recoverable and Non-Recoverable Errors

```python
# Recoverable: retry
if _is_rate_limit_error(e):
    await asyncio.sleep(delay)
    continue

# Non-recoverable: fail immediately
raise_permission_denied_if_403(e)
raise
```

### 5. Avoid Swallowing Exceptions

```python
# Wrong: swallowing the exception
try:
    result = await operation()
except Exception:
    return None  # The problem is hidden

# Correct: handle appropriately or re-raise
try:
    result = await operation()
except SpecificError:
    return default_value  # Has explicit handling logic
except Exception:
    raise  # Other errors propagate upward
```
