"""Singleton Sentence Transformers wrapper for all-MiniLM-L6-v2 embeddings."""

import logging
from typing import List, Optional

import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingEngine:
    """Lazily loads SentenceTransformer('all-MiniLM-L6-v2') for normalized 384-d embeddings."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2") -> None:
        self.model_name = model_name
        self._model = None
        self.available: bool = False
        self.load_error: Optional[str] = None

    def load(self) -> bool:
        """Load the embedding model once at startup. Returns True if available."""
        if self._model is not None:
            return True
        try:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading embedding model '%s'...", self.model_name)
            self._model = SentenceTransformer(self.model_name)
            self.available = True
            self.load_error = None
            logger.info("Embedding model '%s' ready.", self.model_name)
            return True
        except Exception as exc:  # pragma: no cover - optional heavy dependency in dev
            self.available = False
            self.load_error = str(exc)
            logger.warning(
                "SentenceTransformer '%s' unavailable (%s). Using lexical RAG fallback.",
                self.model_name,
                exc.__class__.__name__,
            )
            return False

    def encode(self, texts: List[str]) -> np.ndarray:
        """Return L2-normalized float32 embeddings of shape (len(texts), dim)."""
        if self._model is None and not self.load():
            raise RuntimeError(f"Embedding model unavailable: {self.load_error}")
        vectors = self._model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)
