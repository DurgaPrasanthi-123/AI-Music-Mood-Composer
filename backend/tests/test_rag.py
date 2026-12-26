"""Verify RAG knowledge base loading and category-balanced retrieval."""

from pathlib import Path

from app.rag.kb_loader import load_knowledge_base
from app.rag.retriever import MusicRAGRetriever


def test_kb_loads_records() -> None:
    kb_dir = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"
    records = load_knowledge_base(kb_dir)
    assert len(records) >= 30
    categories = {r["category"] for r in records}
    assert {"emotions_moods", "genres_instruments", "tempo_rhythm_harmony", "scene_soundtracks"} <= categories


def test_retriever_returns_relevant_noir_docs() -> None:
    retriever = MusicRAGRetriever()
    kb_dir = Path(__file__).resolve().parent.parent / "data" / "knowledge_base"
    retriever.kb_records = load_knowledge_base(kb_dir)
    retriever.mode = "lexical_fallback"

    docs, refs = retriever.retrieve_sync("rainy midnight detective walking in neon noir alley")
    assert len(docs) >= 3
    assert len(refs) == len(docs)
    titles = " ".join(d["title"].lower() for d in docs)
    assert "noir" in titles or "rain" in titles
