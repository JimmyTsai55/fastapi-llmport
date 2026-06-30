"""
Base64 encode/decode utility

Provides generic functionality for Base64 encoding/decoding, data URI parsing,
and MIME type extraction.
"""

import base64
from dataclasses import dataclass


class Base64Error(Exception):
    """Base64 processing error"""
    pass


class UnsupportedMimeTypeError(Exception):
    """Unsupported MIME type error"""
    pass


# Image MIME types supported by default
DEFAULT_IMAGE_MIME_TYPES: set[str] = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/bmp",
}

# Document MIME types supported by default
DEFAULT_DOCUMENT_MIME_TYPES: set[str] = {
    "application/pdf",
    "text/plain",
    "text/html",
}


@dataclass
class ParsedDataUri:
    """Parsed data URI"""
    data: bytes
    mime_type: str
    is_base64: bool


def decode_base64(data: str) -> bytes:
    """
    Decode a Base64 string

    Args:
        data: Base64-encoded string

    Returns:
        bytes: The decoded binary data

    Raises:
        Base64Error: When decoding fails
    """
    try:
        return base64.b64decode(data)
    except Exception as e:
        raise Base64Error(f"Base64 decoding failed: {e}")


def encode_base64(data: bytes) -> str:
    """
    Encode binary data as a Base64 string

    Args:
        data: Binary data

    Returns:
        str: The Base64-encoded string
    """
    return base64.b64encode(data).decode("utf-8")


def parse_data_uri(data_uri: str, default_mime: str = "application/octet-stream") -> ParsedDataUri:
    """
    Parse a data URI

    Supported formats:
    - data:image/jpeg;base64,<base64_data>
    - data:text/plain,<text_data>
    - Plain Base64 string

    Args:
        data_uri: A data URI string or a plain Base64 string
        default_mime: Default MIME type (used when it cannot be extracted from the URI)

    Returns:
        ParsedDataUri: The parse result

    Raises:
        Base64Error: When decoding fails
    """
    data_uri = data_uri.strip()
    mime_type = default_mime
    is_base64 = True

    # Check whether it is in data URI format
    if data_uri.startswith("data:"):
        parts = data_uri.split(",", 1)
        if len(parts) != 2:
            raise Base64Error("Invalid data URI format")

        data_prefix = parts[0]  # e.g., "data:image/jpeg;base64"
        data_content = parts[1]

        # Parse the MIME type
        if ":" in data_prefix:
            mime_part = data_prefix.split(":")[1]  # e.g., "image/jpeg;base64"
            mime_components = mime_part.split(";")
            if mime_components:
                mime_type = mime_components[0]

            # Check whether it is base64-encoded
            is_base64 = "base64" in mime_components
    else:
        data_content = data_uri

    # Decode the data
    if is_base64:
        data = decode_base64(data_content)
    else:
        data = data_content.encode("utf-8")

    return ParsedDataUri(data=data, mime_type=mime_type, is_base64=is_base64)


def validate_mime_type(
    mime_type: str,
    allowed_types: set[str] | None = None,
) -> None:
    """
    Validate whether a MIME type is a supported format

    Args:
        mime_type: MIME type string
        allowed_types: Set of allowed MIME types (defaults to image types)

    Raises:
        UnsupportedMimeTypeError: When the MIME type is not supported
    """
    if allowed_types is None:
        allowed_types = DEFAULT_IMAGE_MIME_TYPES

    if mime_type not in allowed_types:
        raise UnsupportedMimeTypeError(
            f"Unsupported MIME type: {mime_type}, "
            f"allowed types: {', '.join(sorted(allowed_types))}"
        )


def create_data_uri(data: bytes, mime_type: str) -> str:
    """
    Build a data URI

    Args:
        data: Binary data
        mime_type: MIME type

    Returns:
        str: The data URI string
    """
    encoded = encode_base64(data)
    return f"data:{mime_type};base64,{encoded}"


def extract_mime_from_data_uri(data_uri: str, default_mime: str = "image/jpeg") -> tuple[str, str]:
    """
    Extract the MIME type and Base64 data from a data URI

    Args:
        data_uri: data URI string
        default_mime: Default MIME type

    Returns:
        tuple[str, str]: (MIME type, Base64 data)
    """
    if not data_uri.startswith("data:"):
        return default_mime, data_uri

    parts = data_uri.split(",", 1)
    if len(parts) != 2:
        return default_mime, data_uri

    data_prefix = parts[0]
    base64_data = parts[1]

    mime_type = default_mime
    if ":" in data_prefix:
        mime_part = data_prefix.split(":")[1]
        extracted_mime = mime_part.split(";")[0]
        if extracted_mime:
            mime_type = extracted_mime

    return mime_type, base64_data
