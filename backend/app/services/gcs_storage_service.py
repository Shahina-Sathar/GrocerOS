"""Google Cloud Storage service for product clearance images."""

from __future__ import annotations

import uuid
from pathlib import PurePosixPath

from fastapi import UploadFile

from app.core.config import settings

IMAGE_ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
IMAGE_MAX_SIZE = 5 * 1024 * 1024  # 5 MB


class GCSStorageService:
    """Handles image uploads to Google Cloud Storage.

    In development/testing, operates in mock mode (logs instead of uploading).
    """

    def __init__(self, mock: bool = False) -> None:
        self.mock = mock
        self._client = None  # Lazy init for production

    async def upload_product_image(
        self,
        file: UploadFile,
        product_id: int,
    ) -> str:
        """Upload a product clearance image to GCS.

        Returns the public URL of the uploaded image.
        """
        content = await file.read()
        content_type = file.content_type or "image/jpeg"

        if content_type not in IMAGE_ALLOWED_CONTENT_TYPES:
            raise ValueError(
                f"Unsupported image type '{content_type}'. "
                f"Allowed: {', '.join(IMAGE_ALLOWED_CONTENT_TYPES)}"
            )

        if len(content) > IMAGE_MAX_SIZE:
            raise ValueError(f"Image too large ({len(content)} bytes). Max: {IMAGE_MAX_SIZE} bytes")

        ext = _ext_from_content_type(content_type)
        filename = f"product_{product_id}_{uuid.uuid4().hex}{ext}"
        blob_path = f"clearance/{filename}"

        if self.mock or not settings.gcs_bucket_name:
            # Mock: return a fake URL
            return f"https://storage.googleapis.com/{settings.gcs_bucket_name}/{blob_path}" if settings.gcs_bucket_name else f"/mock/gcs/{blob_path}"

        return await self._do_upload(blob_path, content, content_type)

    async def delete_product_image(self, image_url: str) -> None:
        """Delete a product clearance image from GCS."""
        if self.mock or not settings.gcs_bucket_name:
            return

        blob_path = self._extract_blob_path(image_url)
        if blob_path:
            await self._do_delete(blob_path)

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _do_upload(self, blob_path: str, content: bytes, content_type: str) -> str:
        from google.cloud import storage  # type: ignore[import-untyped]

        self._ensure_client()
        blob = self._client.bucket(settings.gcs_bucket_name).blob(blob_path)
        blob.upload_from_string(content, content_type=content_type)
        blob.make_public()
        return blob.public_url

    async def _do_delete(self, blob_path: str) -> None:
        from google.cloud import storage  # type: ignore[import-untyped]

        self._ensure_client()
        blob = self._client.bucket(settings.gcs_bucket_name).blob(blob_path)
        blob.delete()

    def _ensure_client(self) -> None:
        if self._client is None:
            from google.cloud import storage

            self._client = storage.Client()

    @staticmethod
    def _extract_blob_path(image_url: str) -> str | None:
        """Extract blob path from a GCS public URL."""
        prefix = f"https://storage.googleapis.com/{settings.gcs_bucket_name}/"
        if image_url.startswith(prefix):
            return image_url[len(prefix) :]
        return None


def _ext_from_content_type(content_type: str) -> str:
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
    }.get(content_type, ".jpg")
