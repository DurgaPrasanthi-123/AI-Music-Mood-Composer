"""Persistent audio storage adapter backed by MongoDB Atlas GridFS."""

import io
import logging
from typing import Tuple

from bson import ObjectId

from app.core.database import db_manager, parse_object_id

logger = logging.getLogger(__name__)


class GridFSStorageProvider:
    """Stores and streams generated audio files directly in MongoDB Atlas GridFS."""

    backend_name = "gridfs"

    async def save_audio(
        self,
        filename: str,
        audio_bytes: bytes,
        mime_type: str,
        metadata: dict | None = None,
    ) -> Tuple[str, int]:
        """Upload audio bytes into GridFS and return (file_id_str, size_bytes)."""
        bucket = db_manager.require_gridfs()
        file_id: ObjectId = await bucket.upload_from_stream(
            filename,
            io.BytesIO(audio_bytes),
            metadata={"content_type": mime_type, **(metadata or {})},
        )
        return str(file_id), len(audio_bytes)

    async def read_audio_bytes(self, file_id_str: str) -> bytes:
        """Download complete audio bytes from GridFS by ID."""
        bucket = db_manager.require_gridfs()
        oid = parse_object_id(file_id_str, "file_id")
        stream = await bucket.open_download_stream(oid)
        try:
            return await stream.read()
        finally:
            await stream.close()

    async def delete_audio(self, file_id_str: str) -> None:
        """Delete an audio file from GridFS if it exists."""
        try:
            bucket = db_manager.require_gridfs()
            oid = parse_object_id(file_id_str, "file_id")
            await bucket.delete(oid)
        except Exception as exc:
            logger.warning("Could not delete GridFS file %s: %s", file_id_str, exc)


storage_provider = GridFSStorageProvider()
