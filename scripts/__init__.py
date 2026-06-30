"""
Generic utility script collection

Provides reusable utility modules that contain no business logic.

Module list:
- retry: Exponential backoff retry mechanism
- base64_utils: Base64 encode/decode utility
- text_utils: Text processing utility
- file_fetcher: File download utility (HTTP/GCS)
- console_utils: Terminal pretty-printing utility
- exceptions: Generic exception classes
- health_check: Health check framework
"""

from .retry import (
    RetryConfig,
    RetryableOperation,
    is_retryable_error,
    retry_with_backoff,
)

from .base64_utils import (
    Base64Error,
    UnsupportedMimeTypeError,
    ParsedDataUri,
    decode_base64,
    encode_base64,
    parse_data_uri,
    validate_mime_type,
    create_data_uri,
    extract_mime_from_data_uri,
)

from .text_utils import (
    merge_texts,
    truncate_text,
    normalize_whitespace,
    count_tokens_approx,
    split_into_chunks,
    extract_json_from_text,
    mask_sensitive_data,
)

from .file_fetcher import (
    DownloadResult,
    FileFetcherProtocol,
    FileFetcher,
    infer_mime_type,
    parse_gcs_url,
    download_file,
    download_from_http,
    download_from_gcs,
)

from .console_utils import (
    ColorTheme,
    StatusItem,
    strip_ansi_codes,
    get_display_width,
    pad_to_width,
    get_gradient_color,
    print_section_header,
    print_config_item,
    print_section_footer,
    print_table,
    print_status_table,
    print_info_line,
    print_success_line,
    print_error_line,
    print_status_box,
)

from .exceptions import (
    AppException,
    ValidationError,
    NotFoundError,
    ExternalServiceError,
    ConfigurationError,
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    TimeoutError,
    create_error_response,
    get_http_status_code,
)

from .health_check import (
    HealthStatus,
    CheckResult,
    HealthCheckResult,
    HealthChecker,
    FunctionHealthChecker,
    HealthCheckRunner,
    check_tcp_connection,
    check_http_endpoint,
)

__all__ = [
    # retry
    "RetryConfig",
    "RetryableOperation",
    "is_retryable_error",
    "retry_with_backoff",
    # base64_utils
    "Base64Error",
    "UnsupportedMimeTypeError",
    "ParsedDataUri",
    "decode_base64",
    "encode_base64",
    "parse_data_uri",
    "validate_mime_type",
    "create_data_uri",
    "extract_mime_from_data_uri",
    # text_utils
    "merge_texts",
    "truncate_text",
    "normalize_whitespace",
    "count_tokens_approx",
    "split_into_chunks",
    "extract_json_from_text",
    "mask_sensitive_data",
    # file_fetcher
    "DownloadResult",
    "FileFetcherProtocol",
    "FileFetcher",
    "infer_mime_type",
    "parse_gcs_url",
    "download_file",
    "download_from_http",
    "download_from_gcs",
    # console_utils
    "ColorTheme",
    "StatusItem",
    "strip_ansi_codes",
    "get_display_width",
    "pad_to_width",
    "get_gradient_color",
    "print_section_header",
    "print_config_item",
    "print_section_footer",
    "print_table",
    "print_status_table",
    "print_info_line",
    "print_success_line",
    "print_error_line",
    "print_status_box",
    # exceptions
    "AppException",
    "ValidationError",
    "NotFoundError",
    "ExternalServiceError",
    "ConfigurationError",
    "AuthenticationError",
    "AuthorizationError",
    "RateLimitError",
    "TimeoutError",
    "create_error_response",
    "get_http_status_code",
    # health_check
    "HealthStatus",
    "CheckResult",
    "HealthCheckResult",
    "HealthChecker",
    "FunctionHealthChecker",
    "HealthCheckRunner",
    "check_tcp_connection",
    "check_http_endpoint",
]
