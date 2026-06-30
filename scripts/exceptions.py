"""
Generic exception classes

Defines the application's base exception classes; all custom exceptions should
inherit from the classes in this module.
"""

from typing import Any


class AppException(Exception):
    """
    Application base exception

    The root class for all custom exceptions, providing a unified error message
    format.

    Attributes:
        message: Error message
        details: Additional error details
        error_code: Error code (optional)
    """

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
        error_code: str | None = None,
    ) -> None:
        """
        Initialize the exception

        Args:
            message: Error message
            details: Additional error details
            error_code: Error code
        """
        self.message = message
        self.details = details or {}
        self.error_code = error_code
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return the error message as a string"""
        parts = [self.message]
        if self.error_code:
            parts.insert(0, f"[{self.error_code}]")
        if self.details:
            parts.append(f"details={self.details}")
        return " - ".join(parts)

    def __repr__(self) -> str:
        """Return the formal string representation of the exception"""
        return (
            f"{self.__class__.__name__}("
            f"message={self.message!r}, "
            f"details={self.details!r}, "
            f"error_code={self.error_code!r})"
        )

    def to_dict(self) -> dict[str, Any]:
        """
        Convert the exception to a dictionary format

        Returns:
            dict: A dictionary containing the error information
        """
        result = {
            "error": self.__class__.__name__,
            "message": self.message,
        }
        if self.error_code:
            result["code"] = self.error_code
        if self.details:
            result["details"] = self.details
        return result


class ValidationError(AppException):
    """
    Data validation error

    Raised when input data validation fails.

    Examples:
        >>> raise ValidationError("Invalid format", {"field": "email"})
    """
    pass


class NotFoundError(AppException):
    """
    Resource not found error

    Raised when the requested resource does not exist.

    Examples:
        >>> raise NotFoundError("The specified resource was not found", {"id": "123"})
    """
    pass


class ExternalServiceError(AppException):
    """
    External service error

    Raised when a call to an external service (such as an API or database) fails.

    Examples:
        >>> raise ExternalServiceError("API call failed", {"url": "https://api.example.com"})
    """
    pass


class ConfigurationError(AppException):
    """
    Configuration error

    Raised when application config is invalid or missing.

    Examples:
        >>> raise ConfigurationError("Missing required environment variable", {"var": "API_KEY"})
    """
    pass


class AuthenticationError(AppException):
    """
    Authentication error

    Raised when authentication fails.

    Examples:
        >>> raise AuthenticationError("Invalid credentials")
    """
    pass


class AuthorizationError(AppException):
    """
    Authorization error

    Raised when a user is not permitted to perform an operation.

    Examples:
        >>> raise AuthorizationError("Not authorized to access this resource", {"resource": "/admin"})
    """
    pass


class RateLimitError(AppException):
    """
    Rate limit error

    Raised when a request exceeds the rate limit.

    Examples:
        >>> raise RateLimitError("Too many requests", {"retry_after": 60})
    """
    pass


class TimeoutError(AppException):
    """
    Timeout error

    Raised when an operation times out.

    Examples:
        >>> raise TimeoutError("Operation timed out", {"timeout_seconds": 30})
    """
    pass


# ============================================================================
# Exception handler helper functions
# ============================================================================

def create_error_response(
    exc: AppException,
    include_details: bool = True,
) -> dict[str, Any]:
    """
    Build a standard error response

    Args:
        exc: The exception object
        include_details: Whether to include detailed information

    Returns:
        dict: A standard error response
    """
    response = {
        "success": False,
        "error": {
            "type": exc.__class__.__name__,
            "message": exc.message,
        },
    }

    if exc.error_code:
        response["error"]["code"] = exc.error_code

    if include_details and exc.details:
        response["error"]["details"] = exc.details

    return response


def get_http_status_code(exc: AppException) -> int:
    """
    Get the corresponding HTTP status code based on the exception type

    Args:
        exc: The exception object

    Returns:
        int: HTTP status code
    """
    status_map = {
        ValidationError: 400,
        NotFoundError: 404,
        AuthenticationError: 401,
        AuthorizationError: 403,
        RateLimitError: 429,
        TimeoutError: 504,
        ExternalServiceError: 502,
        ConfigurationError: 500,
    }

    for exc_type, status_code in status_map.items():
        if isinstance(exc, exc_type):
            return status_code

    return 500  # Defaults to Internal Server Error
