# Concurrency Control and Batch Processing

This document defines the project's concurrency control strategy and batch processing patterns.

---

## 1. Concurrency Control Overview

### Design Goals

1. **Control the API call rate**: avoid triggering 429 Rate Limit
2. **Maximize throughput**: run as much in parallel as the limits allow
3. **Resource management**: avoid overloading memory and connection counts
4. **Configurability**: tune the concurrency level via settings

### Core Mechanism

```python
import asyncio

# Semaphore: controls the number of tasks running concurrently
semaphore = asyncio.Semaphore(max_concurrent)

async with semaphore:
    # At most max_concurrent tasks run this block at the same time
    result = await some_async_operation()
```

---

## 2. Semaphore Usage Patterns

### Basic Pattern

```python
async def process_with_limit(
    items: list[Any],
    max_concurrent: int,
) -> list[Result]:
    """Limit concurrency with a Semaphore"""

    semaphore = asyncio.Semaphore(max_concurrent)

    async def process_one(item: Any) -> Result:
        async with semaphore:
            return await do_work(item)

    tasks = [process_one(item) for item in items]
    return await asyncio.gather(*tasks)
```

### Service Method Signature Pattern

```python
class SomeService(BaseService):
    async def process_batch(
        self,
        items: list[Any],
        semaphore: asyncio.Semaphore | None = None,
    ) -> list[Result]:
        """
        Batch processing that supports an externally supplied Semaphore

        Args:
            items: items to process
            semaphore: optional Semaphore, used to share across methods

        When semaphore is None, no concurrency control is applied
        """
        async def process_with_semaphore(item: Any) -> Result:
            if semaphore:
                async with semaphore:
                    return await self.process_single(item)
            else:
                return await self.process_single(item)

        tasks = [process_with_semaphore(item) for item in items]
        return await asyncio.gather(*tasks)
```

---

## 3. Shared Semaphore Pattern

### Problem Scenario

```python
# Problem: two batches each control concurrency on their own, but the total
# concurrency may exceed the limit
async def analyze_all(...):
    # Assume max_concurrent = 5

    # Task A: its own Semaphore, at most 5 concurrent
    results_a = await self.analyze_items(context, group_a)  # internal Semaphore(5)

    # Task B: another Semaphore of its own, at most 5 concurrent
    results_b = await self.analyze_items(context, group_b)  # internal Semaphore(5)

    # If A and B run at the same time, total concurrency may reach 10!
```

### Solution: Shared Semaphore

```python
async def analyze_all(
    self,
    context: str,
    group_a: list[str],
    group_b: list[str],
) -> tuple[list[ItemResult], list[ItemResult]]:
    """
    Analyze two groups of items, using a shared Semaphore to control total concurrency
    """
    # Create a shared Semaphore (the concurrency cap is injected via the
    # constructor, not read from global settings)
    semaphore = asyncio.Semaphore(self._max_concurrent)

    # Both batches share the same Semaphore
    task_a = self.analyze_items(context, group_a, semaphore=semaphore)
    task_b = self.analyze_items(context, group_b, semaphore=semaphore)

    # Run in parallel, but total concurrency is bounded by the Semaphore
    results_a, results_b = await asyncio.gather(task_a, task_b)
    return results_a, results_b
```

### Effect

```
max_concurrent = 5

Timeline:
t0: [general_1, general_2, category_1, category_2, category_3] (5 items)
t1: [general_3, general_4, category_4, category_5, general_5] (5 items)
...

Total concurrency is always <= 5
```

---

## 4. Using asyncio.gather

### Basic Usage

```python
# Run multiple coroutines in parallel
results = await asyncio.gather(
    coroutine_1(),
    coroutine_2(),
    coroutine_3(),
)
# results = [result_1, result_2, result_3]
```

### The return_exceptions Parameter

```python
# return_exceptions=False (default)
# Any exception propagates upward immediately
results = await asyncio.gather(*tasks)

# return_exceptions=True
# Exceptions are returned as results and do not interrupt other tasks
results = await asyncio.gather(*tasks, return_exceptions=True)
for i, result in enumerate(results):
    if isinstance(result, Exception):
        logger.error(f"Task {i} failed: {result}")
```

### This Project's Strategy

```python
# Recommended: do not use return_exceptions=True
# Reason: let exceptions propagate naturally and be handled uniformly by the API layer

async def analyze_product_items(...) -> list[ItemResult]:
    tasks = [
        analyze_with_semaphore(item_code)
        for item_code in item_codes
    ]

    # Do not use return_exceptions=True
    # Any failure causes the entire batch to fail
    results = await asyncio.gather(*tasks)
    return results
```

---

## 5. Batch Processing Patterns

### Extraction Batch Processing

```python
class ExtractionService(BaseService):
    async def process_batch(
        self,
        file_uris: list[str],
    ) -> list[ExtractionItem]:
        """
        Batch extraction processing

        Characteristics:
        - Uses an internal Semaphore
        - Each file is processed independently
        - Collects all results (including failed ones)
        """
        # The concurrency cap is injected via the constructor (self._max_concurrent),
        # not read from global settings
        semaphore = asyncio.Semaphore(self._max_concurrent)

        async def process_one(index: int, uri: str) -> ExtractionItem:
            async with semaphore:
                try:
                    text = await self.extract_text(uri)
                    return ExtractionItem(
                        index=index,
                        file_uri=uri,
                        extraction_text=text,
                        is_success=True,
                    )
                except Exception as e:
                    return ExtractionItem(
                        index=index,
                        file_uri=uri,
                        extraction_text="",
                        is_success=False,
                        error_message=str(e),
                    )

        tasks = [
            process_one(i, uri)
            for i, uri in enumerate(file_uris)
        ]

        # Use return_exceptions=True to ensure all results are collected
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle any unexpected exceptions
        processed = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed.append(ExtractionItem(
                    index=i,
                    file_uri=file_uris[i],
                    extraction_text="",
                    is_success=False,
                    error_message=str(result),
                ))
            else:
                processed.append(result)

        return processed
```

### Analysis Batch Processing

```python
class AnalysisService(BaseService):
    async def analyze_items(
        self,
        context: str,
        items: list[str],
        semaphore: asyncio.Semaphore | None = None,
    ) -> list[ItemResult]:
        """
        Analyze the supplied items in parallel

        Characteristics:
        - items are provided by the caller (the Service is not responsible for "where items come from")
        - Supports an external Semaphore (shared across methods)
        - Does not use return_exceptions (lets errors propagate upward)
        """
        logger.info(
            "Starting parallel analysis of %d items, max concurrency: %d",
            len(items), self._max_concurrent,
        )

        async def analyze_with_semaphore(item: str) -> ItemResult:
            if semaphore:
                async with semaphore:
                    return await self.analyze_single_item(context, item)
            else:
                return await self.analyze_single_item(context, item)

        tasks = [analyze_with_semaphore(item) for item in items]
        results = await asyncio.gather(*tasks)
        return results
```

---

## 6. Concurrency Configuration

### Settings Item

```python
# app/core/config.py

class Settings(BaseSettings):
    # LLM batch concurrency cap (read in deps and then injected into the
    # Service; not read from global settings inside the Service)
    llm_max_concurrent: int = 5
```

### Environment Variable

```env
# .env
LLM_MAX_CONCURRENT=5
```

> The Service receives `max_concurrent` via its constructor (see the injection pattern in [config.md](config.md) Section 6); it does not read `settings` directly.

### Tuning Recommendations

| Scenario | Recommended Value | Reason |
|------|--------|------|
| Development/testing | 2-3 | Reduce API calls and avoid rate limiting |
| Production | 5-10 | Balance throughput and stability |
| High-quota accounts | 10-20 | Fully utilize the quota |

---

## 7. Logging

### Concurrency Start

```python
logger.info("Starting parallel processing of %d items, max concurrency: %d", len(items), max_concurrent)
```

### Single Item Completion

```python
logger.info("Completed item %s (took %.2fs)", item_id, elapsed)
```

### Batch Completion

```python
logger.info("Batch complete: succeeded %d/%d", success_count, total_count)
```

---

## 8. Error Handling Strategies

### Strategy 1: Fast Fail

```python
# Any error immediately terminates the entire batch
results = await asyncio.gather(*tasks)  # without return_exceptions
```

**Applicable scenarios**:
- All items must succeed
- The whole operation is meaningless if some items fail

### Strategy 2: Graceful Degradation

```python
# Collect all results, including failed ones
results = await asyncio.gather(*tasks, return_exceptions=True)

successes = [r for r in results if not isinstance(r, Exception)]
failures = [r for r in results if isinstance(r, Exception)]

if failures:
    logger.warning(f"{len(failures)}/{len(results)} tasks failed")
```

**Applicable scenarios**:
- Partial success still has value
- You need to know which items failed

### This Project's Choice

| Service | Strategy | Reason |
|------|------|------|
| Extraction | Graceful degradation | A few failed files do not affect the others |
| Analysis | Fast fail | Analysis results require completeness |

---

## 9. Best Practices

### 1. Method Signatures Support Passing in a Semaphore

```python
async def process_batch(
    self,
    items: list[Any],
    semaphore: asyncio.Semaphore | None = None,
) -> list[Result]:
    """Allow an externally supplied Semaphore"""
```

### 2. Create the Shared Semaphore at the Coordination Layer

```python
async def coordinate_operations(...):
    semaphore = asyncio.Semaphore(max_concurrent)

    await asyncio.gather(
        operation_a(..., semaphore=semaphore),
        operation_b(..., semaphore=semaphore),
    )
```

### 3. Log the Concurrency State

```python
logger.info(
    f"Starting batch processing of {len(items)} items, "
    f"max concurrency: {max_concurrent}"
)
```

### 4. Avoid Nested Semaphores

```python
# Avoid: nested Semaphores can lead to deadlock
async with outer_semaphore:
    async with inner_semaphore:  # dangerous!
        await operation()

# Recommended: use a single Semaphore
async with semaphore:
    await operation()
```

### 5. Don't Set the Semaphore Value Too High

```python
# Dangerous: may trigger rate limiting
semaphore = asyncio.Semaphore(100)

# Safe: a reasonable concurrency level
semaphore = asyncio.Semaphore(5)
```

### 6. Consider the Interaction Between Retries and Concurrency

```python
# Retries must still respect the concurrency limit
async def process_with_retry(item, semaphore):
    async with semaphore:
        for attempt in range(max_retries):
            try:
                return await do_work(item)
            except RateLimitError:
                await asyncio.sleep(delay)
        raise MaxRetriesExceeded()
```

---

## 10. Advanced Patterns

### Dynamically Adjusting Concurrency

```python
class AdaptiveConcurrency:
    """Dynamically adjust the concurrency level based on the error rate"""

    def __init__(self, initial: int = 5, min_val: int = 1, max_val: int = 20):
        self.current = initial
        self.min = min_val
        self.max = max_val
        self.error_count = 0
        self.success_count = 0

    def record_success(self):
        self.success_count += 1
        if self.success_count > 10 and self.current < self.max:
            self.current += 1
            self.success_count = 0

    def record_error(self):
        self.error_count += 1
        if self.error_count > 3 and self.current > self.min:
            self.current -= 1
            self.error_count = 0

    def get_semaphore(self) -> asyncio.Semaphore:
        return asyncio.Semaphore(self.current)
```

### Priority Queue

```python
import asyncio
from asyncio import PriorityQueue

async def process_with_priority(items: list[tuple[int, Any]]):
    """
    Process items by priority

    items: [(priority, item), ...]
    The smaller the priority, the higher it ranks
    """
    queue: PriorityQueue = PriorityQueue()
    for priority, item in items:
        await queue.put((priority, item))

    async def worker():
        while not queue.empty():
            priority, item = await queue.get()
            await process_item(item)
            queue.task_done()

    workers = [asyncio.create_task(worker()) for _ in range(max_workers)]
    await queue.join()
```
