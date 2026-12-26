"""FAISS IndexFlatIP vector store for cosine-similarity retrieval."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class FaissVectorStore:
    """Manages saving, loading, and searching a cosine-similarity FAISS index."""

    def __init__(self, index_path: str | Path, meta_path: str | Path) -> None:
        self.index_path = Path(index_path)
        self.meta_path = Path(meta_path)
        self._index = None
        self.metadata: List[Dict[str, Any]] = []
        self.available: bool = False

    def build_and_save(self, embeddings: np.ndarray, records: List[Dict[str, Any]]) -> None:
        """Build IndexFlatIP from L2-normalized embeddings and persist index + metadata."""
        import faiss

        if embeddings.ndim != 2 or embeddings.shape[0] != len(records):
            raise ValueError("Embeddings rows must match number of metadata records.")

        dim = embeddings.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(np.ascontiguousarray(embeddings, dtype=np.float32))

        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.meta_path.parent.mkdir(parents=True, exist_ok=True)

        faiss.write_index(index, str(self.index_path))
        with self.meta_path.open("w", encoding="utf-8") as fh:
            json.dump(records, fh, indent=2, ensure_ascii=False)

        self._index = index
        self.metadata = records
        self.available = True
        logger.info("Saved FAISS index (%d vectors, dim=%d) to %s", len(records), dim, self.index_path)

    def load(self) -> bool:
        """Load prebuilt FAISS index and parallel metadata file."""
        if not self.index_path.exists() or not self.meta_path.exists():
            logger.warning(
                "FAISS index files not found (%s, %s). Run scripts/build_faiss_index.py.",
                self.index_path,
                self.meta_path,
            )
            return False
        try:
            import faiss

            self._index = faiss.read_index(str(self.index_path))
            with self.meta_path.open("r", encoding="utf-8") as fh:
                self.metadata = json.load(fh)
            self.available = True
            logger.info("Loaded FAISS index with %d records.", len(self.metadata))
            return True
        except Exception as exc:  # pragma: no cover - optional heavy dependency in dev
            self.available = False
            logger.warning("FAISS load failed (%s). Using lexical RAG fallback.", exc.__class__.__name__)
            return False

    def search(self, query_vector: np.ndarray, top_k: int = 10) -> List[Tuple[Dict[str, Any], float]]:
        """Search index using normalized query vector and return (record, score) pairs."""
        if not self.available or self._index is None or not self.metadata:
            return []
        q = np.ascontiguousarray(query_vector.reshape(1, -1), dtype=np.float32)
        k = min(top_k, len(self.metadata))
        scores, indices = self._index.search(q, k)
        results: List[Tuple[Dict[str, Any], float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < 0 or idx >= len(self.metadata):
                continue
            results.append((self.metadata[idx], float(score)))
        return results
