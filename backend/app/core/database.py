"""MongoDB Atlas connection manager using PyMongo's native AsyncMongoClient."""

import logging
from typing import Optional

from bson import ObjectId
from bson.errors import InvalidId
from gridfs import AsyncGridFSBucket
from pymongo import ASCENDING, DESCENDING, TEXT, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import get_settings
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Holds the singleton AsyncMongoClient and GridFS bucket for the app lifecycle."""

    client: Optional[AsyncMongoClient] = None
    db: Optional[AsyncDatabase] = None
    gridfs: Optional[AsyncGridFSBucket] = None
    connected: bool = False

    async def connect(self) -> None:
        """Connect to MongoDB Atlas, ping, and ensure recommended indexes exist."""
        settings = get_settings()
        try:
            self.client = AsyncMongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=5000,
            )
            self.db = self.client[settings.MONGODB_DB_NAME]
            await self.client.admin.command("ping")
            self.gridfs = AsyncGridFSBucket(self.db, bucket_name="audio_files")
            self.connected = True
            logger.info("Connected to MongoDB database '%s'", settings.MONGODB_DB_NAME)
            await self.ensure_indexes()
        except PyMongoError as exc:
            self.connected = False
            logger.warning(
                "MongoDB Atlas connection failed on startup (%s). API will report degraded health.",
                exc.__class__.__name__,
            )

    async def ensure_indexes(self) -> None:
        """Create indexes idempotently for fast queries and uniqueness."""
        if self.db is None:
            return
        try:
            await self.db.users.create_index([("email", ASCENDING)], unique=True)
            await self.db.projects.create_index(
                [("user_id", ASCENDING), ("updated_at", DESCENDING)]
            )
            await self.db.scenes.create_index(
                [("project_id", ASCENDING), ("order_index", ASCENDING)]
            )
            await self.db.scenes.create_index([("user_id", ASCENDING)])
            await self.db.compositions.create_index(
                [("user_id", ASCENDING), ("created_at", DESCENDING)]
            )
            await self.db.compositions.create_index(
                [("scene_id", ASCENDING), ("created_at", DESCENDING)]
            )
            await self.db.compositions.create_index(
                [
                    ("input_text", TEXT),
                    ("metadata.suggested_title", TEXT),
                    ("metadata.tags", TEXT),
                ]
            )
            await self.db.generation_jobs.create_index(
                [("user_id", ASCENDING), ("created_at", DESCENDING)]
            )
            await self.db.tracks.create_index(
                [("user_id", ASCENDING), ("created_at", DESCENDING)]
            )
            await self.db.tracks.create_index(
                [("user_id", ASCENDING), ("is_favorite", ASCENDING)]
            )
            await self.db.tracks.create_index(
                [("user_id", ASCENDING), ("collection_ids", ASCENDING)]
            )
            await self.db.tracks.create_index(
                [("title", TEXT), ("tags", TEXT), ("prompt_used", TEXT)]
            )
            await self.db.collections.create_index(
                [("user_id", ASCENDING), ("name", ASCENDING)], unique=True
            )
            await self.db.history_logs.create_index(
                [("user_id", ASCENDING), ("created_at", DESCENDING)]
            )
            logger.info("MongoDB indexes ensured.")
        except PyMongoError as exc:
            logger.warning("Failed to ensure one or more MongoDB indexes: %s", exc)

    async def disconnect(self) -> None:
        """Close the MongoDB client cleanly during shutdown."""
        if self.client is not None:
            await self.client.close()
        self.client = None
        self.db = None
        self.gridfs = None
        self.connected = False
        logger.info("MongoDB connection closed.")

    def require_db(self) -> AsyncDatabase:
        if self.db is None or not self.connected:
            raise AppError(
                message="Database is currently unavailable. Check MONGODB_URI and Atlas network access.",
                code="DATABASE_UNAVAILABLE",
                status_code=503,
            )
        return self.db

    def require_gridfs(self) -> AsyncGridFSBucket:
        if self.gridfs is None or not self.connected:
            raise AppError(
                message="Audio storage (GridFS) is currently unavailable.",
                code="STORAGE_UNAVAILABLE",
                status_code=503,
            )
        return self.gridfs


db_manager = DatabaseManager()


def parse_object_id(raw_id: str, field_name: str = "id") -> ObjectId:
    """Safely parse a string into a MongoDB ObjectId."""
    if not raw_id:
        raise AppError(
            message=f"Invalid {field_name} format: '{raw_id}'",
            code="INVALID_ID",
            status_code=400,
        )
    try:
        return ObjectId(raw_id)
    except (InvalidId, TypeError) as exc:
        raise AppError(
            message=f"Invalid {field_name} format: '{raw_id}'",
            code="INVALID_ID",
            status_code=400,
        ) from exc


def serialize_doc(doc: Optional[dict]) -> Optional[dict]:
    """Convert top-level and nested ObjectIds to strings for JSON responses."""
    if doc is None:
        return None
    out = {}
    for key, value in doc.items():
        if key == "_id":
            out["id"] = str(value)
        elif isinstance(value, ObjectId):
            out[key] = str(value)
        elif isinstance(value, list):
            out[key] = [
                str(item)
                if isinstance(item, ObjectId)
                else (serialize_doc(item) if isinstance(item, dict) else item)
                for item in value
            ]
        elif isinstance(value, dict):
            out[key] = serialize_doc(value)
        else:
            out[key] = value
    return out
