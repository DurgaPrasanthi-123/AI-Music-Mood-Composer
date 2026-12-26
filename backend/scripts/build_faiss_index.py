"""Offline script to embed curated knowledge-base JSON files and build the FAISS index.

Usage (from backend/ directory):
    python scripts/build_faiss_index.py
"""

import sys
from pathlib import Path

# Allow running directly as `python scripts/build_faiss_index.py`
BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.rag.embedder import EmbeddingEngine  # noqa: E402
from app.rag.kb_loader import load_knowledge_base  # noqa: E402
from app.rag.vector_store import FaissVectorStore  # noqa: E402


def main() -> None:
    settings = get_settings()
    kb_dir = BACKEND_ROOT / settings.KB_DIR
    index_path = BACKEND_ROOT / settings.FAISS_INDEX_PATH
    meta_path = BACKEND_ROOT / settings.FAISS_META_PATH

    records = load_knowledge_base(kb_dir)
    if not records:
        print(f"ERROR: No knowledge-base records found in {kb_dir}")
        sys.exit(1)

    embedder = EmbeddingEngine(model_name=settings.EMBEDDING_MODEL)
    if not embedder.load():
        print(f"ERROR: Could not load SentenceTransformer '{settings.EMBEDDING_MODEL}': {embedder.load_error}")
        print("Tip: Use Python 3.11 or 3.12 and install backend/requirements.txt.")
        sys.exit(1)

    texts = [r["embed_text"] for r in records]
    print(f"Embedding {len(texts)} music knowledge-base records with {settings.EMBEDDING_MODEL}...")
    vectors = embedder.encode(texts)

    store = FaissVectorStore(index_path=index_path, meta_path=meta_path)
    store.build_and_save(embeddings=vectors, records=records)
    print(f"SUCCESS: Built FAISS index at {index_path}")
    print(f"Metadata written to {meta_path}")


if __name__ == "__main__":
    main()
