"""
File download utility

Supports file downloads from HTTP/HTTPS and Google Cloud Storage (GCS).
"""

import asyncio
import logging
import re
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import unquote, urlparse

logger = logging.getLogger(__name__)

# HTTP request timeout config (seconds)
DEFAULT_TIMEOUT = 30.0

# GCS URL patterns
GCS_URI_PATTERN = re.compile(r"gs://([^/]+)/(.+)")
GCS_HTTPS_PATTERN = re.compile(r"https://storage\.googleapis\.com/([^/]+)/(.+)")


# MIME type mapping table
MIME_TYPE_MAPPING: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".txt": "text/plain",
    ".html": "text/html",
    ".json": "application/json",
    ".xml": "application/xml",
}


@dataclass
class DownloadResult:
    """Download result"""
    content: bytes
    mime_type: str
    source: str  # "http", "gcs"


class FileFetcherProtocol(Protocol):
    """Abstract interface for a file downloader"""

    async def download(self, url: str) -> DownloadResult:
        """Download a file"""
        ...


def infer_mime_type(path: str, default: str = "application/octet-stream") -> str:
    """
    Infer the MIME type from a file path

    Args:
        path: File path
        default: Default MIME type

    Returns:
        str: MIME type
    """
    lower_path = path.lower()

    for ext, mime_type in MIME_TYPE_MAPPING.items():
        if lower_path.endswith(ext):
            return mime_type

    return default


def parse_gcs_url(url: str) -> tuple[str, str] | None:
    """
    Parse a GCS URL

    Supported formats:
    - gs://bucket/path/to/file
    - https://storage.googleapis.com/bucket/path/to/file

    Args:
        url: GCS URL

    Returns:
        tuple[str, str] | None: (bucket_name, blob_path) or None
    """
    # gs:// format
    if url.startswith("gs://"):
        match = GCS_URI_PATTERN.match(url)
        if match:
            return match.group(1), match.group(2)

    # HTTPS format
    match = GCS_HTTPS_PATTERN.match(url)
    if match:
        # URL-decode the path
        return match.group(1), unquote(match.group(2))

    return None


async def download_from_http(
    url: str,
    timeout: float = DEFAULT_TIMEOUT,
) -> DownloadResult:
    """
    Download a file from HTTP/HTTPS

    Args:
        url: HTTP/HTTPS URL
        timeout: Request timeout in seconds

    Returns:
        DownloadResult: The download result
    """
    try:
        import httpx
    except ImportError:
        raise ImportError("httpx must be installed: pip install httpx")

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.get(url)
        response.raise_for_status()

        content_type = response.headers.get("content-type", "application/octet-stream")
        mime_type = content_type.split(";")[0].strip()

        return DownloadResult(
            content=response.content,
            mime_type=mime_type,
            source="http",
        )


async def download_from_gcs(
    bucket_name: str,
    blob_path: str,
    credentials_path: str | None = None,
    project_id: str | None = None,
) -> DownloadResult:
    """
    Download a file from Google Cloud Storage

    Args:
        bucket_name: GCS bucket name
        blob_path: Blob path
        credentials_path: Service account credentials path (optional)
        project_id: GCP project ID (optional)

    Returns:
        DownloadResult: The download result
    """
    try:
        from google.cloud import storage
        from google.oauth2 import service_account
    except ImportError:
        raise ImportError(
            "google-cloud-storage must be installed: pip install google-cloud-storage"
        )

    import os

    # Create the Storage Client
    if credentials_path and os.path.exists(credentials_path):
        credentials = service_account.Credentials.from_service_account_file(
            credentials_path
        )
        storage_client = storage.Client(credentials=credentials, project=project_id)
    else:
        storage_client = storage.Client(project=project_id)

    bucket = storage_client.bucket(bucket_name)
    blob = bucket.blob(blob_path)

    # Synchronous download via run_in_executor
    loop = asyncio.get_event_loop()
    content = await loop.run_in_executor(None, blob.download_as_bytes)

    # Determine the MIME type
    mime_type = blob.content_type
    if not mime_type:
        mime_type = infer_mime_type(blob_path)

    logger.info(f"Successfully downloaded from GCS: gs://{bucket_name}/{blob_path}, MIME: {mime_type}")

    return DownloadResult(
        content=content,
        mime_type=mime_type,
        source="gcs",
    )


async def download_file(
    url: str,
    credentials_path: str | None = None,
    project_id: str | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> DownloadResult:
    """
    Download a file (automatically detecting the source)

    Supports HTTP/HTTPS and GCS URLs.

    Args:
        url: File URL
        credentials_path: GCS service account credentials path (optional)
        project_id: GCP project ID (optional)
        timeout: HTTP request timeout in seconds

    Returns:
        DownloadResult: The download result
    """
    # Check whether this is a GCS URL
    gcs_info = parse_gcs_url(url)
    if gcs_info:
        bucket_name, blob_path = gcs_info
        return await download_from_gcs(
            bucket_name=bucket_name,
            blob_path=blob_path,
            credentials_path=credentials_path,
            project_id=project_id,
        )

    # Otherwise, download via HTTP
    return await download_from_http(url, timeout=timeout)


class FileFetcher:
    """
    File downloader

    Encapsulates file download logic, supporting HTTP and GCS.
    """

    def __init__(
        self,
        credentials_path: str | None = None,
        project_id: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ):
        """
        Initialize the file downloader

        Args:
            credentials_path: GCS service account credentials path
            project_id: GCP project ID
            timeout: HTTP request timeout in seconds
        """
        self._credentials_path = credentials_path
        self._project_id = project_id
        self._timeout = timeout

    async def download(self, url: str) -> DownloadResult:
        """
        Download a file

        Args:
            url: File URL

        Returns:
            DownloadResult: The download result
        """
        return await download_file(
            url=url,
            credentials_path=self._credentials_path,
            project_id=self._project_id,
            timeout=self._timeout,
        )
