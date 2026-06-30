# Logging and Console Output Specification

This document defines the project's logging and terminal output architecture.

---

## 1. Environment Configuration

### Dual-Environment Support

| Environment | APP_ENV | Output Format | Purpose |
| -------- | ------- | ----------------- | ------------------ |
| Local development | `local` | Colorlog colored output | Development debugging |
| Cloud deployment | `cloud` | GCP JSON format | Cloud Logging integration |

### How to Configure

```env
# .env
APP_ENV=local        # or cloud
LOG_LEVEL=INFO       # DEBUG, INFO, WARNING, ERROR, CRITICAL
```

---

## 2. Logging Configuration System

### Core Module

```
app/core/logging_config.py
├── GCPJsonFormatter           # GCP Cloud Logging compatible format
├── HttpStatusColoredFormatter # HTTP status code coloring
├── setup_logging()            # Initial setup (WARNING level)
└── enable_configured_logging() # Switch to the configured level
```

### Two-Phase Setup Strategy

```python
# Phase 1: Early startup, use WARNING level
# Purpose: avoid logging output interfering with the startup visual output
setup_logging()

# Phase 2: After initialization completes, switch to the configured level
enable_configured_logging()
```

### Formatter Classes

#### GCPJsonFormatter (Cloud Environment)

```python
class GCPJsonFormatter(logging.Formatter):
    """Convert logs to a GCP Cloud Logging compatible JSON format"""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "severity": record.levelname,
            "message": record.getMessage(),
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "logger": record.name,
            "source": f"{record.pathname}:{record.lineno}",
        }
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry, ensure_ascii=False)
```

#### HttpStatusColoredFormatter (Local Environment)

```python
class HttpStatusColoredFormatter(colorlog.ColoredFormatter):
    """Automatically color HTTP status codes"""

    # Status code color mapping
    # 2xx: green
    # 3xx: cyan
    # 4xx: yellow
    # 5xx: red
```

---

## 3. Terminal Output Utilities

### Core Module

```
app/utils/console.py
├── print_startup_banner()      # ASCII art banner
├── print_section_header()      # Section header
├── print_config_item()         # Configuration item
├── print_status_box()          # Status box
└── print_health_check_table()  # Health check table
```

### Design Principles

- Visual output uses plain `print()`, not routed through logging
- Supports display-width calculation for Chinese characters and Emoji
- Separated from the logging system to avoid format interference

---

## 4. Usage Specification

### How to Obtain a Logger

```python
import logging

logger = logging.getLogger(__name__)
```

### Log Level Usage

| Level | Purpose | Example |
| -------- | ---------------- | ------------------ |
| DEBUG    | Detailed debugging info | Variable values, loop state |
| INFO     | General flow info | Service startup, request start |
| WARNING  | Warning but does not affect execution | Deprecated features, performance issues |
| ERROR    | Error but recoverable | API call failure, retry |
| CRITICAL | Critical error | Service cannot start |

### Structured Logging

```python
# Recommended: use f-strings and include key information
logger.info(f"Starting to process {len(items)} items for {product}")
logger.error(f"Item {item_code} processing failed: {error}")

# Avoid: too terse
logger.info("Starting processing")
logger.error("Failed")
```

### Handling Sensitive Information

```python
# Forbidden: logging sensitive information
logger.info(f"API Key: {api_key}")

# Allowed: logging masked information
logger.info(f"API Key: {api_key[:4]}***")
```

---

## 5. Startup Logging Flow

### Complete Flow

```
1. print_startup_banner()       # Visual output (plain print)
2. setup_logging()              # Set up logging (WARNING level)
3. print_section_header()       # Configuration info header
4. print_config_item()          # Each configuration item
5. Run health checks
6. print_health_check_table()   # Check results
7. enable_configured_logging()  # Switch to the configured level
8. logger.info("Application ready")  # Formal logging begins
```

### Configuration Item Output

```python
# Use print_config_item() to output configuration (list only fields present in config.md)
print_config_item("Chat Provider", settings.llm_provider)
print_config_item("Chat Model", settings.active_model)
print_config_item("Embedding Provider", settings.embedding_provider)
```

---

## 6. Best Practices

### 1. Avoid Using the Logger Before Logging Is Configured

```python
# Wrong: using the logger before setup_logging()
logger.info("Starting up")  # May not output correctly
setup_logging()

# Correct: configure first, then use
setup_logging()
logger.info("Starting up")
```

### 2. Separate Visual Output from Business Logging

```python
# Visual output uses plain print()
print_startup_banner()
print_health_check_table(results)

# Business logging uses the logger
logger.info("Health checks complete")
```

### 3. Keep Logging Consistent

```python
# Consistent start/end format
logger.info(f"Starting execution of {task_name}")
# ... execute the task ...
logger.info(f"Finished executing {task_name}, took {elapsed:.2f}s")
```

### 4. Exception Logging

```python
try:
    result = await some_operation()
except Exception as e:
    logger.exception(f"Operation failed: {e}")  # Automatically includes traceback
    raise
```
