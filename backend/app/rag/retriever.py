"""Hybrid RAG retriever combining FAISS semantic search with category-balanced selection."""

import asyncio
import logging
import math
import re
import time
from collections import Counter, defaultdict
from typing import Any, Dict, List, Tuple

from app.core.config import get_settings
from app.core.languages import has_non_latin_script, normalize_language
from app.core.metrics import record_rag_retrieval
from app.rag.embedder import EmbeddingEngine
from app.rag.kb_loader import load_knowledge_base
from app.rag.vector_store import FaissVectorStore

logger = logging.getLogger(__name__)

# Ensures Groq receives balanced guidance across all musical dimensions.
CATEGORY_QUOTAS = {
    "scene_soundtracks": 2,
    "emotions_moods": 2,
    "genres_instruments": 2,
    "tempo_rhythm_harmony": 1,
}

# Unicode-aware tokenizer preserves Telugu (\u0C00-\u0C7F), Hindi/Devanagari (\u0900-\u097F),
# Tamil (\u0B80-\u0BFF), and accented Latin words in lexical fallback mode.
_TOKEN_RE = re.compile(r"[\w\u0900-\u097F\u0B80-\u0BFF\u0C00-\u0C7F]+", re.UNICODE)


def _tokenize(text: str) -> List[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t != "_" and len(t) > 1]


async def normalize_query_for_rag(query: str, language: str = "en") -> str:
    """Normalize non-English queries into English keywords via Groq for MiniLM/FAISS retrieval.

    Falls back gracefully to the original query if Groq is unavailable or fails.
    """
    cleaned = (query or "").strip()
    if not cleaned:
        return cleaned

    lang_code = normalize_language(language)
    if lang_code == "en" and not has_non_latin_script(cleaned):
        return cleaned

    try:
        from app.ai.groq_client import groq_client
        from app.ai.output_parser import parse_json_object
        from app.ai.prompt_templates import build_query_translation_prompt

        if not groq_client.is_configured:
            return cleaned

        raw, _model = await groq_client.complete_json(
            system_prompt="You are a concise translator for music-mood vector search. Return JSON only.",
            user_prompt=build_query_translation_prompt(cleaned, lang_code),
            temperature=0.2,
            max_tokens=700,
            use_fast_model=True,
        )
        parsed = parse_json_object(raw)
        english_query = str(parsed.get("english_query") or "").strip()
        if english_query:
            logger.info("Normalized %s RAG query to English (%d chars).", lang_code, len(english_query))
            return english_query
    except Exception as exc:
        logger.warning(
            "RAG query normalization failed for language '%s' (%s). Falling back to original query.",
            lang_code,
            exc.__class__.__name__,
        )
    return cleaned


def _lexical_similarity(query: str, record: Dict[str, Any]) -> float:
    """Lightweight cosine-overlap fallback used only if FAISS/torch cannot run locally."""
    q_tokens = Counter(_tokenize(query))
    doc_text = f"{record.get('title', '')} {' '.join(record.get('tags', []))} {record.get('content', '')}"
    d_tokens = Counter(_tokenize(doc_text))
    if not q_tokens or not d_tokens:
        return 0.0
    common = set(q_tokens) & set(d_tokens)
    dot = sum(q_tokens[t] * d_tokens[t] for t in common)
    norm_q = math.sqrt(sum(v * v for v in q_tokens.values()))
    norm_d = math.sqrt(sum(v * v for v in d_tokens.values()))
    tag_boost = 0.0
    query_lower = query.lower()
    for tag in record.get("tags", []):
        if tag.lower() in query_lower:
            tag_boost += 0.12
    return min(0.99, (dot / (norm_q * norm_d)) + tag_boost)


class MusicRAGRetriever:
    """Singleton retriever loaded on FastAPI startup."""

    def __init__(self) -> None:
        settings = get_settings()
        self.embedder = EmbeddingEngine(model_name=settings.EMBEDDING_MODEL)
        self.store = FaissVectorStore(
            index_path=settings.FAISS_INDEX_PATH,
            meta_path=settings.FAISS_META_PATH,
        )
        self.kb_records: List[Dict[str, Any]] = []
        self.mode: str = "uninitialized"

    def initialize(self) -> None:
        """Load curated KB records and, if available, the SentenceTransformer + FAISS index."""
        settings = get_settings()
        self.kb_records = load_knowledge_base(settings.KB_DIR)

        if settings.RAG_USE_FAISS:
            index_ok = self.store.load()
            embed_ok = self.embedder.load() if index_ok else False
        else:
            index_ok = False
            embed_ok = False
            logger.info("FAISS disabled by configuration. Using lexical RAG fallback.")

        if index_ok and embed_ok:
            self.mode = "faiss"
            logger.info("RAG retriever active in FAISS semantic mode (%s).", settings.EMBEDDING_MODEL)
        elif self.kb_records:
            self.mode = "lexical_fallback"
            logger.info(
                "RAG retriever active in lexical fallback mode (%d KB records loaded).",
                len(self.kb_records),
            )
        else:
            self.mode = "empty"
            logger.warning("RAG retriever has no knowledge-base records.")

    def _select_balanced(
        self,
        scored: List[Tuple[Dict[str, Any], float]],
        min_score: float,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """Pick top records per category up to CATEGORY_QUOTAS for diverse context."""
        buckets: Dict[str, List[Tuple[Dict[str, Any], float]]] = defaultdict(list)
        for rec, score in sorted(scored, key=lambda pair: pair[1], reverse=True):
            if score < min_score:
                continue
            buckets[rec.get("category", "other")].append((rec, score))

        selected: List[Tuple[Dict[str, Any], float]] = []
        for cat, quota in CATEGORY_QUOTAS.items():
            selected.extend(buckets[cat][:quota])

        # Fallback: if threshold filtered out everything, keep the top 3 matches anyway.
        if not selected and scored:
            selected = sorted(scored, key=lambda pair: pair[1], reverse=True)[:3]

        selected.sort(key=lambda pair: pair[1], reverse=True)
        return selected

    def retrieve_sync(self, query: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Return (selected_records_for_prompt, reference_metadata_for_db)."""
        settings = get_settings()
        start = time.perf_counter()
        mode = self.mode
        try:
            if self.mode == "faiss":
                q_vec = self.embedder.encode([query])
                raw_hits = self.store.search(q_vec[0], top_k=settings.RAG_TOP_K)
                selected = self._select_balanced(raw_hits, min_score=settings.RAG_MIN_SCORE)
            elif self.kb_records:
                scored = [(rec, _lexical_similarity(query, rec)) for rec in self.kb_records]
                selected = self._select_balanced(scored, min_score=0.08)
            else:
                selected = []

            context_docs: List[Dict[str, Any]] = []
            refs: List[Dict[str, Any]] = []
            for rec, score in selected:
                context_docs.append(
                    {
                        "id": rec["id"],
                        "category": rec["category"],
                        "title": rec["title"],
                        "content": rec["content"],
                        "score": round(float(score), 4),
                    }
                )
                refs.append(
                    {
                        "kb_id": rec["id"],
                        "category": rec["category"],
                        "title": rec["title"],
                        "score": round(float(score), 4),
                    }
                )

            duration = time.perf_counter() - start
            mean_score = (
                sum(float(score) for _, score in selected) / len(selected) if selected else None
            )
            record_rag_retrieval(
                mode=mode,
                status="success",
                duration_sec=duration,
                num_docs=len(selected),
                mean_score=mean_score,
            )
            return context_docs, refs
        except Exception:
            record_rag_retrieval(
                mode=mode,
                status="failure",
                duration_sec=time.perf_counter() - start,
            )
            raise

    async def retrieve(self, query: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Run embedding/search in a worker thread so FastAPI's event loop stays unblocked."""
        return await asyncio.to_thread(self.retrieve_sync, query)

    @staticmethod
    def format_context_block(context_docs: List[Dict[str, Any]]) -> str:
        """Render retrieved music-theory records cleanly for LLM prompt injection."""
        if not context_docs:
            return "No additional knowledge-base context retrieved."
        lines = []
        for idx, doc in enumerate(context_docs, start=1):
            lines.append(
                f"[{idx}] ({doc['category']}) {doc['title']} "
                f"[relevance={doc['score']:.2f}]\n    {doc['content']}"
            )
        return "\n".join(lines)


rag_retriever = MusicRAGRetriever()
