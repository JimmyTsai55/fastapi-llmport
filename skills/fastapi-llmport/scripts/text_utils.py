"""
Text processing utility

Provides generic functionality for text merging, truncation, and formatting.
"""

from typing import Sequence


def merge_texts(
    texts: Sequence[tuple[str, str]],
    separator: str = "\n\n",
) -> str:
    """
    Merge multiple text blocks

    Args:
        texts: List of texts, each item being a (label, content) tuple
        separator: Separator between blocks

    Returns:
        str: The merged text

    Example:
        >>> merge_texts([
        ...     ("Source A", "Content A"),
        ...     ("Source B", "Content B"),
        ... ])
        "【Source A】\\nContent A\\n\\n【Source B】\\nContent B"
    """
    parts = []

    for label, content in texts:
        content = content.strip() if content else ""
        if content:
            parts.append(f"【{label}】\n{content}")

    return separator.join(parts) if parts else ""


def truncate_text(
    text: str,
    max_length: int = 500,
    suffix: str = "...",
) -> str:
    """
    Truncate text to a specified length

    Args:
        text: The original text
        max_length: Maximum length
        suffix: Truncation suffix

    Returns:
        str: The truncated text
    """
    if len(text) <= max_length:
        return text

    return text[: max_length - len(suffix)] + suffix


def normalize_whitespace(text: str) -> str:
    """
    Normalize whitespace characters

    Replace multiple consecutive whitespace characters with a single space and
    strip leading and trailing whitespace.

    Args:
        text: The original text

    Returns:
        str: The normalized text
    """
    import re
    return re.sub(r"\s+", " ", text).strip()


def count_tokens_approx(text: str, chars_per_token: float = 4.0) -> int:
    """
    Estimate the token count of a text (approximate)

    Args:
        text: The original text
        chars_per_token: Average number of characters per token (default 4)

    Returns:
        int: The estimated token count
    """
    return int(len(text) / chars_per_token)


def split_into_chunks(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 100,
) -> list[str]:
    """
    Split a long text into multiple chunks

    Args:
        text: The original text
        chunk_size: Maximum length of each chunk
        overlap: Overlap length between adjacent chunks

    Returns:
        list[str]: The list of chunks
    """
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)

        # Starting position of the next chunk
        start = end - overlap

        # Avoid an infinite loop
        if overlap >= chunk_size:
            start = end

    return chunks


def extract_json_from_text(text: str) -> str | None:
    """
    Extract a JSON block from text

    Supports stripping markdown code block markers.

    Args:
        text: Text that may contain JSON

    Returns:
        str | None: The extracted JSON string, or None if none is found
    """
    text = text.strip()

    # Remove markdown code block markers
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]

    if text.endswith("```"):
        text = text[:-3]

    text = text.strip()

    # Check whether it is a valid JSON format
    if (text.startswith("{") and text.endswith("}")) or \
       (text.startswith("[") and text.endswith("]")):
        return text

    return None


def mask_sensitive_data(
    text: str,
    patterns: dict[str, str] | None = None,
) -> str:
    """
    Mask sensitive data

    Args:
        text: The original text
        patterns: Custom regular expression patterns and replacement strings.
                  By default masks: email, phone number, national ID number

    Returns:
        str: The masked text
    """
    import re

    if patterns is None:
        patterns = {
            # Email
            r"[\w\.-]+@[\w\.-]+\.\w+": "[EMAIL]",
            # Taiwan mobile phone number
            r"09\d{2}-?\d{3}-?\d{3}": "[PHONE]",
            # Taiwan national ID number
            r"[A-Z][12]\d{8}": "[ID]",
            # Credit card number (16 digits)
            r"\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}": "[CARD]",
        }

    result = text
    for pattern, replacement in patterns.items():
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

    return result
