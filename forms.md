# Code Templates

This document provides code templates for each layer to ensure new features follow the architecture conventions.

---

## 1. Protocol Templates

### Basic Protocol

```python
# protocols/<name>.py
"""
<Name> abstract interface

Defines the abstract interface for <feature description>,
so that business logic does not depend directly on a specific implementation.
"""

from typing import Any, Protocol, runtime_checkable


@runtime_checkable
class <Name>Protocol(Protocol):
    """
    <Name> abstract interface

    Defines the methods for <feature description>, which can be implemented by different providers.
    """

    async def <method_name>(
        self,
        param1: str,
        param2: list[Any],
    ) -> <ReturnType>:
        """
        <method description>

        Args:
            param1: <parameter description>
            param2: <parameter description>

        Returns:
            <return description>
        """
        ...
```

### Strongly-Typed Protocol (Recommended)

```python
# protocols/<name>.py
from dataclasses import dataclass
from typing import Literal, Protocol, runtime_checkable


@dataclass(frozen=True)
class <Name>Config:
    """<Name> configuration"""
    option1: str
    option2: int
    option3: float | None = None


@dataclass(frozen=True)
class <Name>Request:
    """<Name> request"""
    type: Literal["type_a", "type_b"]
    data: str | bytes
    metadata: dict | None = None


@dataclass(frozen=True)
class <Name>Response:
    """<Name> response"""
    result: str
    success: bool
    error: str | None = None


@runtime_checkable
class <Name>Protocol(Protocol):
    """<Name> abstract interface"""

    async def process(
        self,
        request: <Name>Request,
        config: <Name>Config,
    ) -> <Name>Response:
        """Process a request"""
        ...
```

---

## 2. Adapter Template

```python
# adapters/<provider>.py
"""
<Provider> adapter

Implements <Name>Protocol, wrapping calls to the <Provider> SDK.
"""

from typing import Any

from <external_sdk> import Client

from app.protocols.<name> import (
    <Name>Config,
    <Name>Protocol,
    <Name>Request,
    <Name>Response,
)


class <Provider>Adapter:
    """
    <Provider> adapter

    Wraps the <Provider> SDK and implements the <Name>Protocol interface.
    """

    def __init__(self, client: Client) -> None:
        """
        Initialize the <Provider>Adapter

        Args:
            client: <Provider> client instance
        """
        self._client = client

    def _to_sdk_config(self, config: <Name>Config) -> Any:
        """Convert the abstract Config into the SDK-specific format"""
        return {
            "option1": config.option1,
            "option2": config.option2,
            # SDK-specific conversion logic
        }

    def _to_sdk_request(self, request: <Name>Request) -> Any:
        """Convert the abstract Request into the SDK-specific format"""
        # SDK-specific conversion logic
        ...

    def _to_response(self, sdk_response: Any) -> <Name>Response:
        """Convert the SDK response into the abstract Response"""
        return <Name>Response(
            result=sdk_response.get("result", ""),
            success=sdk_response.get("success", False),
            error=sdk_response.get("error"),
        )

    async def process(
        self,
        request: <Name>Request,
        config: <Name>Config,
    ) -> <Name>Response:
        """
        Call the <Provider> API to process the request

        Args:
            request: abstract request object
            config: abstract configuration object

        Returns:
            <Name>Response: abstract response object
        """
        sdk_config = self._to_sdk_config(config)
        sdk_request = self._to_sdk_request(request)

        sdk_response = await self._client.process(
            request=sdk_request,
            config=sdk_config,
        )

        return self._to_response(sdk_response)
```

---

## 3. Service Templates

### Base Class

```python
# services/base.py
from abc import ABC

from app.protocols.<name> import <Name>Protocol


class BaseService(ABC):
    """
    Abstract base class for Services

    All Service classes should inherit from this class,
    obtaining the required Protocol instances via dependency injection.
    """

    def __init__(
        self,
        client: <Name>Protocol,
        model_name: str,
    ) -> None:
        """
        Initialize the Service

        Args:
            client: client instance (implements <Name>Protocol)
            model_name: model name
        """
        self._client = client
        self._model_name = model_name

    @property
    def client(self) -> <Name>Protocol:
        """Get the client"""
        return self._client

    @property
    def model_name(self) -> str:
        """Get the model name"""
        return self._model_name
```

### Domain Service

```python
# services/<domain>.py
"""
<Domain> service

Performs <business description> using <feature description>.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from app.protocols.<name> import <Name>Config, <Name>Protocol, <Name>Request
from app.schemas.<domain> import <Domain>Result
from app.services.base import BaseService

logger = logging.getLogger(__name__)


@dataclass
class <Domain>ServiceConfig:
    """<Domain> Service configuration"""
    max_concurrent: int = 5
    retry_max_attempts: int = 3
    retry_base_delay: float = 1.0
    retry_max_delay: float = 30.0


class <Domain>Service(BaseService):
    """
    <Domain> service class

    <feature description>
    """

    def __init__(
        self,
        client: <Name>Protocol,
        model_name: str,
        config: <Domain>ServiceConfig,
    ) -> None:
        """
        Initialize the <Domain>Service

        Args:
            client: client instance
            model_name: model name
            config: service configuration
        """
        super().__init__(client=client, model_name=model_name)
        self._config = config

    async def process_single(
        self,
        input_data: Any,
    ) -> <Domain>Result:
        """
        Process a single item

        Args:
            input_data: input data

        Returns:
            <Domain>Result: processing result
        """
        try:
            request = <Name>Request(
                type="type_a",
                data=input_data,
            )
            config = <Name>Config(
                option1="value",
                option2=100,
            )

            response = await self.client.process(
                request=request,
                config=config,
            )

            return <Domain>Result(
                success=response.success,
                data=response.result,
            )

        except Exception as e:
            logger.error(f"Processing failed: {e}")
            return <Domain>Result(
                success=False,
                error=str(e),
            )

    async def process_batch(
        self,
        items: list[Any],
    ) -> list[<Domain>Result]:
        """
        Process multiple items in batch (with concurrency control)

        Args:
            items: list of items to process

        Returns:
            list[<Domain>Result]: list of processing results
        """
        semaphore = asyncio.Semaphore(self._config.max_concurrent)

        async def process_with_semaphore(item: Any) -> <Domain>Result:
            async with semaphore:
                return await self.process_single(item)

        tasks = [process_with_semaphore(item) for item in items]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Handle exceptions
        processed = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Item {i} raised an exception: {result}")
                processed.append(<Domain>Result(success=False, error=str(result)))
            else:
                processed.append(result)

        return processed
```

---

## 4. Use Case Template

```python
# use_cases/<action>_<domain>.py
"""
<Action> <Domain> Use Case

Orchestrates multiple Services to complete <business flow description>.
"""

import logging
from dataclasses import dataclass

from app.schemas.<domain> import <Domain>Request, <Domain>Response
from app.services.<service1> import <Service1>
from app.services.<service2> import <Service2>

logger = logging.getLogger(__name__)


@dataclass
class <Action><Domain>UseCaseResult:
    """Use Case execution result"""
    success: bool
    data: <Domain>Response | None = None
    error: str | None = None


class <Action><Domain>UseCase:
    """
    <Action> <Domain> Use Case

    Execution flow:
    1. <step 1 description>
    2. <step 2 description>
    3. <step 3 description>
    """

    def __init__(
        self,
        service1: <Service1>,
        service2: <Service2>,
    ) -> None:
        """
        Initialize the Use Case

        Args:
            service1: <Service1> instance
            service2: <Service2> instance
        """
        self._service1 = service1
        self._service2 = service2

    async def execute(
        self,
        request: <Domain>Request,
    ) -> <Action><Domain>UseCaseResult:
        """
        Execute the Use Case

        Args:
            request: request object

        Returns:
            <Action><Domain>UseCaseResult: execution result
        """
        try:
            logger.info("Step 1: <step description>")
            step1_result = await self._execute_step1(request)

            logger.info("Step 2: <step description>")
            step2_result = await self._execute_step2(step1_result)

            logger.info("Step 3: <step description>")
            final_result = await self._execute_step3(step2_result)

            return <Action><Domain>UseCaseResult(
                success=True,
                data=final_result,
            )

        except Exception as e:
            logger.exception(f"Use Case execution failed: {e}")
            return <Action><Domain>UseCaseResult(
                success=False,
                error=str(e),
            )

    async def _execute_step1(self, request: <Domain>Request):
        """Step 1: <description>"""
        ...

    async def _execute_step2(self, prev_result):
        """Step 2: <description>"""
        ...

    async def _execute_step3(self, prev_result) -> <Domain>Response:
        """Step 3: <description>"""
        ...
```

---

## 5. Dependency Injection Template

```python
# api/v1/deps.py
from typing import Annotated

from fastapi import Depends

from app.adapters.<provider> import <Provider>Adapter
from app.core.clients import get_client, get_model_name
from app.core.config import settings
from app.protocols.<name> import <Name>Protocol
from app.services.<domain> import <Domain>Service, <Domain>ServiceConfig
from app.use_cases.<action>_<domain> import <Action><Domain>UseCase


# =============================================================================
# Protocol dependencies
# =============================================================================

def get_<name>_client(client: ClientDep) -> <Name>Protocol:
    """
    Get the <Name> client (abstract interface)

    Wraps the concrete Client as a <Name>Protocol.
    """
    return <Provider>Adapter(client)


<Name>ClientDep = Annotated[<Name>Protocol, Depends(get_<name>_client)]


# =============================================================================
# Service dependencies
# =============================================================================

def get_<domain>_service(
    client: <Name>ClientDep,
    model_name: ModelNameDep,
) -> <Domain>Service:
    """Get a <Domain>Service instance"""
    config = <Domain>ServiceConfig(
        max_concurrent=settings.<domain>_max_concurrent,
        retry_max_attempts=settings.<domain>_retry_max_attempts,
    )
    return <Domain>Service(
        client=client,
        model_name=model_name,
        config=config,
    )


<Domain>ServiceDep = Annotated[<Domain>Service, Depends(get_<domain>_service)]


# =============================================================================
# Use Case dependencies
# =============================================================================

def get_<action>_<domain>_use_case(
    service1: <Service1>Dep,
    service2: <Service2>Dep,
) -> <Action><Domain>UseCase:
    """Get an <Action><Domain>UseCase instance"""
    return <Action><Domain>UseCase(
        service1=service1,
        service2=service2,
    )


<Action><Domain>UseCaseDep = Annotated[
    <Action><Domain>UseCase,
    Depends(get_<action>_<domain>_use_case)
]
```

---

## 6. API Endpoint Template

```python
# api/v1/<domain>.py
"""
<Domain> API routes

Provides API endpoints for <feature description>.
"""

import logging

from fastapi import APIRouter, HTTPException, status

from app.api.v1.deps import <Action><Domain>UseCaseDep
from app.schemas.<domain> import <Domain>Request, <Domain>Response

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/<domain>",
    tags=["<Domain>"],
)


@router.post(
    "/<action>",
    response_model=<Domain>Response,
    summary="<API summary>",
    description="<detailed API description>",
)
async def <action>_<domain>(
    request: <Domain>Request,
    use_case: <Action><Domain>UseCaseDep,
) -> <Domain>Response:
    """
    <API feature description>

    Args:
        request: request object
        use_case: Use Case instance (injected via Depends)

    Returns:
        <Domain>Response: response object

    Raises:
        HTTPException: when an error occurs during processing
    """
    logger.info(f"Starting to process <domain> <action>")

    result = await use_case.execute(request)

    if not result.success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.error,
        )

    return result.data


@router.get(
    "/health",
    summary="Health check",
)
async def health_check() -> dict[str, str]:
    """Health check endpoint"""
    return {"status": "healthy", "service": "<domain>"}
```

---

## 7. Schema Template

```python
# schemas/<domain>.py
"""
<Domain> data models

Defines the request and response models related to <Domain>.
"""

from typing import Literal

from pydantic import BaseModel, Field


class <Domain>Request(BaseModel):
    """<Domain> request model"""

    input_data: str = Field(
        ...,
        description="input data",
        examples=["example_value"],
    )
    option: Literal["option_a", "option_b"] = Field(
        default="option_a",
        description="processing option",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "input_data": "example_value",
                    "option": "option_a",
                }
            ]
        }
    }


class <Domain>Result(BaseModel):
    """<Domain> single result"""

    success: bool = Field(..., description="whether it succeeded")
    data: str | None = Field(default=None, description="processing result")
    error: str | None = Field(default=None, description="error message")


class <Domain>Response(BaseModel):
    """<Domain> response model"""

    results: list[<Domain>Result] = Field(..., description="list of processing results")
    summary: str = Field(..., description="summary")
    overall_success: bool = Field(..., description="whether the overall operation succeeded")
```

---

## 8. Exception Template

```python
# exceptions/<domain>.py
"""
<Domain> exception definitions
"""

from app.exceptions.base import AppException


class <Domain>Error(AppException):
    """<Domain> base exception"""
    pass


class <Domain>ValidationError(<Domain>Error):
    """<Domain> validation error"""
    pass


class <Domain>ProcessingError(<Domain>Error):
    """<Domain> processing error"""
    pass


class <Domain>ExternalServiceError(<Domain>Error):
    """<Domain> external service error"""
    pass
```

```python
# exceptions/handlers.py - add the Handler
from fastapi import Request
from fastapi.responses import JSONResponse

from app.exceptions.<domain> import (
    <Domain>ValidationError,
    <Domain>ProcessingError,
    <Domain>ExternalServiceError,
)


def register_<domain>_exception_handlers(app):
    """Register the <Domain> exception handlers"""

    @app.exception_handler(<Domain>ValidationError)
    async def validation_handler(request: Request, exc: <Domain>ValidationError):
        return JSONResponse(
            status_code=400,
            content={"error": exc.message, "type": "validation_error"}
        )

    @app.exception_handler(<Domain>ProcessingError)
    async def processing_handler(request: Request, exc: <Domain>ProcessingError):
        return JSONResponse(
            status_code=500,
            content={"error": exc.message, "type": "processing_error"}
        )

    @app.exception_handler(<Domain>ExternalServiceError)
    async def external_handler(request: Request, exc: <Domain>ExternalServiceError):
        return JSONResponse(
            status_code=502,
            content={"error": exc.message, "type": "external_service_error"}
        )
```
