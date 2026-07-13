"""
Health check framework

Provides a generic framework for application health checks, supporting
concurrent execution of multiple check items.
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Coroutine

logger = logging.getLogger(__name__)


class HealthStatus(str, Enum):
    """Health status enum"""
    OK = "ok"
    ERROR = "error"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"


@dataclass
class CheckResult:
    """Single check result"""
    name: str
    status: HealthStatus
    latency_ms: float | None = None
    message: str | None = None
    error: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class HealthCheckResult:
    """Complete health check result"""
    overall_status: HealthStatus
    checks: dict[str, CheckResult] = field(default_factory=dict)
    failed_checks: list[str] = field(default_factory=list)
    total_latency_ms: float | None = None


class HealthChecker(ABC):
    """Abstract base class for health checkers"""

    @property
    @abstractmethod
    def name(self) -> str:
        """Check item name"""
        ...

    @abstractmethod
    async def check(self) -> CheckResult:
        """
        Execute the health check

        Returns:
            CheckResult: The check result
        """
        ...


class FunctionHealthChecker(HealthChecker):
    """
    Function-based health checker

    Wraps an arbitrary async function as a health checker.
    """

    def __init__(
        self,
        name: str,
        check_func: Callable[[], Coroutine[Any, Any, bool | dict[str, Any]]],
        description: str | None = None,
    ):
        """
        Initialize the checker

        Args:
            name: Check item name
            check_func: Check function returning True/False or a dict with details
            description: Check item description
        """
        self._name = name
        self._check_func = check_func
        self._description = description

    @property
    def name(self) -> str:
        return self._name

    async def check(self) -> CheckResult:
        """Execute the health check"""
        start_time = time.perf_counter()

        try:
            result = await self._check_func()
            latency = (time.perf_counter() - start_time) * 1000

            if isinstance(result, bool):
                return CheckResult(
                    name=self._name,
                    status=HealthStatus.OK if result else HealthStatus.ERROR,
                    latency_ms=round(latency, 2),
                )
            elif isinstance(result, dict):
                status = result.get("status", HealthStatus.OK)
                if isinstance(status, str):
                    status = HealthStatus(status)

                return CheckResult(
                    name=self._name,
                    status=status,
                    latency_ms=round(latency, 2),
                    message=result.get("message"),
                    error=result.get("error"),
                    details=result.get("details", {}),
                )
            else:
                return CheckResult(
                    name=self._name,
                    status=HealthStatus.OK,
                    latency_ms=round(latency, 2),
                )

        except Exception as e:
            latency = (time.perf_counter() - start_time) * 1000
            logger.error(f"Health check [{self._name}] failed: {e}")

            return CheckResult(
                name=self._name,
                status=HealthStatus.ERROR,
                latency_ms=round(latency, 2),
                error=str(e),
            )


class HealthCheckRunner:
    """
    Health check runner

    Manages and executes multiple health check items.
    """

    def __init__(self):
        """Initialize the runner"""
        self._checkers: list[HealthChecker] = []

    def register(self, checker: HealthChecker) -> "HealthCheckRunner":
        """
        Register a health checker

        Args:
            checker: A health checker instance

        Returns:
            self: Supports method chaining
        """
        self._checkers.append(checker)
        return self

    def register_func(
        self,
        name: str,
        check_func: Callable[[], Coroutine[Any, Any, bool | dict[str, Any]]],
        description: str | None = None,
    ) -> "HealthCheckRunner":
        """
        Register a check function

        Args:
            name: Check item name
            check_func: Check function
            description: Check item description

        Returns:
            self: Supports method chaining
        """
        checker = FunctionHealthChecker(name, check_func, description)
        return self.register(checker)

    async def run_all(
        self,
        parallel: bool = True,
        stop_on_error: bool = False,
    ) -> HealthCheckResult:
        """
        Execute all health checks

        Args:
            parallel: Whether to run concurrently
            stop_on_error: Whether to stop at the first error

        Returns:
            HealthCheckResult: The complete check result
        """
        start_time = time.perf_counter()

        results: dict[str, CheckResult] = {}
        failed_checks: list[str] = []

        if parallel:
            # Run concurrently
            tasks = [checker.check() for checker in self._checkers]
            check_results = await asyncio.gather(*tasks, return_exceptions=True)

            for checker, result in zip(self._checkers, check_results):
                if isinstance(result, Exception):
                    check_result = CheckResult(
                        name=checker.name,
                        status=HealthStatus.ERROR,
                        error=str(result),
                    )
                else:
                    check_result = result

                results[checker.name] = check_result

                if check_result.status == HealthStatus.ERROR:
                    failed_checks.append(checker.name)
        else:
            # Run sequentially
            for checker in self._checkers:
                try:
                    check_result = await checker.check()
                except Exception as e:
                    check_result = CheckResult(
                        name=checker.name,
                        status=HealthStatus.ERROR,
                        error=str(e),
                    )

                results[checker.name] = check_result

                if check_result.status == HealthStatus.ERROR:
                    failed_checks.append(checker.name)
                    if stop_on_error:
                        break

        total_latency = (time.perf_counter() - start_time) * 1000

        # Determine the overall status
        if failed_checks:
            if len(failed_checks) == len(self._checkers):
                overall_status = HealthStatus.ERROR
            else:
                overall_status = HealthStatus.DEGRADED
        else:
            overall_status = HealthStatus.OK

        return HealthCheckResult(
            overall_status=overall_status,
            checks=results,
            failed_checks=failed_checks,
            total_latency_ms=round(total_latency, 2),
        )

    async def run_single(self, name: str) -> CheckResult | None:
        """
        Execute a single health check

        Args:
            name: Check item name

        Returns:
            CheckResult | None: The check result, or None if not found
        """
        for checker in self._checkers:
            if checker.name == name:
                return await checker.check()
        return None


# ============================================================================
# Common check functions
# ============================================================================

async def check_tcp_connection(
    host: str,
    port: int,
    timeout: float = 5.0,
) -> dict[str, Any]:
    """
    Check a TCP connection

    Args:
        host: Host address
        port: Port number
        timeout: Timeout in seconds

    Returns:
        dict: The check result
    """
    try:
        _, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout,
        )
        writer.close()
        await writer.wait_closed()

        return {"status": HealthStatus.OK}

    except asyncio.TimeoutError:
        return {
            "status": HealthStatus.ERROR,
            "error": f"Connection timed out ({timeout}s)",
        }
    except Exception as e:
        return {
            "status": HealthStatus.ERROR,
            "error": str(e),
        }


async def check_http_endpoint(
    url: str,
    expected_status: int = 200,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """
    Check an HTTP endpoint

    Args:
        url: Endpoint URL
        expected_status: Expected HTTP status code
        timeout: Timeout in seconds

    Returns:
        dict: The check result
    """
    try:
        import httpx
    except ImportError:
        return {
            "status": HealthStatus.ERROR,
            "error": "httpx must be installed",
        }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)

            if response.status_code == expected_status:
                return {
                    "status": HealthStatus.OK,
                    "details": {"status_code": response.status_code},
                }
            else:
                return {
                    "status": HealthStatus.ERROR,
                    "error": f"Expected status code {expected_status}, got {response.status_code}",
                    "details": {"status_code": response.status_code},
                }

    except Exception as e:
        return {
            "status": HealthStatus.ERROR,
            "error": str(e),
        }
