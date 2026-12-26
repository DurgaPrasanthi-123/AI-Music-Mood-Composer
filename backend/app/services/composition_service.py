"""Core composition service orchestrating RAG retrieval, Groq LLM analysis, and persistence."""

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from app.ai.groq_client import groq_client
from app.ai.output_parser import normalize_concept, parse_composition_payload, parse_json_object
from app.ai.prompt_templates import (
    COMPOSER_SYSTEM_PROMPT,
    REFINE_SYSTEM_PROMPT,
    build_analyze_user_prompt,
    build_refine_user_prompt,
)
from app.core.config import get_settings
from app.core.database import db_manager, parse_object_id, serialize_doc
from app.core.exceptions import ExternalServiceError, NotFoundError
from app.core.languages import normalize_language
from app.models.composition_schemas import (
    AnalyzeRequest,
    CompositionResponse,
    RefinePromptRequest,
    RegenerateConceptsRequest,
)
from app.rag.retriever import normalize_query_for_rag, rag_retriever
from app.services.history_service import log_history_event

logger = logging.getLogger(__name__)


async def analyze_and_compose(
    user_id: str,
    payload: AnalyzeRequest,
    continuity_context: Optional[str] = None,
) -> CompositionResponse:
    """Run RAG -> Groq LLM -> Pydantic validation -> MongoDB save -> history log."""
    settings = get_settings()
    db = db_manager.require_db()

    lang = normalize_language(payload.language)
    raw_rag_query = " ".join(
        p for p in [payload.scene_title or "", payload.desired_mood_hint or "", payload.description] if p
    )
    rag_query = await normalize_query_for_rag(raw_rag_query, language=lang)
    context_docs, rag_refs = await rag_retriever.retrieve(rag_query)
    rag_context_text = rag_retriever.format_context_block(context_docs)

    user_prompt = build_analyze_user_prompt(
        description=payload.description,
        rag_context=rag_context_text,
        num_concepts=payload.preferences.num_concepts,
        duration_sec=payload.preferences.duration_sec,
        vocal_mode=payload.preferences.vocal_mode,
        scene_title=payload.scene_title,
        desired_mood_hint=payload.desired_mood_hint,
        preferred_genre=payload.preferences.preferred_genre,
        preferred_instruments=payload.preferences.preferred_instruments,
        preferred_tempo_bpm=payload.preferences.preferred_tempo_bpm,
        preferred_intensity=payload.preferences.preferred_intensity,
        continuity_context=continuity_context,
        language=lang,
    )

    raw_text, model_used = await groq_client.complete_json(
        system_prompt=COMPOSER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.75,
        max_tokens=2400,
    )

    try:
        emotions, concepts, metadata = parse_composition_payload(
            raw_text=raw_text,
            model_used=model_used,
            embedding_model=settings.EMBEDDING_MODEL,
            rag_mode=rag_retriever.mode,
            language=lang,
        )
    except Exception as exc:
        logger.error("Failed to parse Groq composition JSON: %s", exc)
        raise ExternalServiceError(
            message="AI returned an unexpected format. Please try again.",
            code="AI_PARSE_ERROR",
        ) from exc

    now = datetime.now(timezone.utc)
    doc = {
        "user_id": parse_object_id(user_id, "user_id"),
        "project_id": parse_object_id(payload.project_id, "project_id") if payload.project_id else None,
        "scene_id": parse_object_id(payload.scene_id, "scene_id") if payload.scene_id else None,
        "input_text": payload.description.strip(),
        "scene_title": payload.scene_title.strip() if payload.scene_title else None,
        "language": lang,
        "input_source": payload.input_source or "text",
        "input_preferences": payload.preferences.model_dump(),
        "emotions": emotions.model_dump(),
        "rag_context_refs": rag_refs,
        "concepts": [c.model_dump() for c in concepts],
        "metadata": metadata.model_dump(),
        "created_at": now,
    }
    res = await db.compositions.insert_one(doc)
    doc["_id"] = res.inserted_id
    comp = CompositionResponse(**serialize_doc(doc))

    await log_history_event(
        user_id=user_id,
        event_type="analyze",
        input_summary=payload.scene_title or payload.description,
        composition_id=comp.id,
        project_id=payload.project_id,
        scene_id=payload.scene_id,
        detected_emotions=[comp.emotions.primary, *comp.emotions.secondary[:3]],
        selected_prompt=comp.concepts[0].audio_prompt if comp.concepts else None,
    )
    return comp


async def get_composition(user_id: str, composition_id: str) -> CompositionResponse:
    db = db_manager.require_db()
    doc = await db.compositions.find_one(
        {
            "_id": parse_object_id(composition_id, "composition_id"),
            "user_id": parse_object_id(user_id, "user_id"),
        }
    )
    if not doc:
        raise NotFoundError("Composition not found.")
    return CompositionResponse(**serialize_doc(doc))


async def regenerate_concepts(
    user_id: str,
    composition_id: str,
    payload: RegenerateConceptsRequest,
) -> CompositionResponse:
    """Generate fresh alternative music concepts for an existing composition."""
    settings = get_settings()
    db = db_manager.require_db()
    oid = parse_object_id(composition_id, "composition_id")
    uid = parse_object_id(user_id, "user_id")
    existing = await db.compositions.find_one({"_id": oid, "user_id": uid})
    if not existing:
        raise NotFoundError("Composition not found.")

    lang = normalize_language(existing.get("language"))
    rag_query = await normalize_query_for_rag(existing["input_text"], language=lang)
    context_docs, rag_refs = await rag_retriever.retrieve(rag_query)
    rag_context_text = rag_retriever.format_context_block(context_docs)
    prefs = existing.get("input_preferences", {})

    exclude = list(payload.exclude_genres)
    if not exclude:
        for concept in existing.get("concepts", []):
            exclude.extend(concept.get("genres", [])[:1])

    user_prompt = build_analyze_user_prompt(
        description=existing["input_text"],
        rag_context=rag_context_text,
        num_concepts=payload.num_concepts,
        duration_sec=prefs.get("duration_sec", 30),
        vocal_mode=prefs.get("vocal_mode", "instrumental"),
        scene_title=existing.get("scene_title"),
        direction_note=payload.direction_note or "Explore fresher, distinct musical directions.",
        exclude_genres=list(dict.fromkeys(exclude))[:6],
        language=lang,
    )

    raw_text, model_used = await groq_client.complete_json(
        system_prompt=COMPOSER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.88,
        max_tokens=2400,
    )

    try:
        emotions, concepts, metadata = parse_composition_payload(
            raw_text=raw_text,
            model_used=model_used,
            embedding_model=settings.EMBEDDING_MODEL,
            rag_mode=rag_retriever.mode,
            language=lang,
        )
    except Exception as exc:
        raise ExternalServiceError(
            message="Failed to parse regenerated concepts. Please retry.",
            code="AI_PARSE_ERROR",
        ) from exc

    await db.compositions.update_one(
        {"_id": oid, "user_id": uid},
        {
            "$set": {
                "emotions": emotions.model_dump(),
                "concepts": [c.model_dump() for c in concepts],
                "metadata": metadata.model_dump(),
                "rag_context_refs": rag_refs,
            }
        },
    )
    updated = await db.compositions.find_one({"_id": oid, "user_id": uid})
    comp = CompositionResponse(**serialize_doc(updated))

    await log_history_event(
        user_id=user_id,
        event_type="concept_regenerate",
        input_summary=payload.direction_note or f"Regenerated concepts for: {existing['input_text'][:100]}",
        composition_id=comp.id,
        project_id=comp.project_id,
        scene_id=comp.scene_id,
        detected_emotions=[comp.emotions.primary, *comp.emotions.secondary[:3]],
        selected_prompt=comp.concepts[0].audio_prompt if comp.concepts else None,
    )
    return comp


async def refine_concept_prompt(
    user_id: str,
    composition_id: str,
    payload: RefinePromptRequest,
) -> CompositionResponse:
    """Refine a single concept's prompt and musical parameters using natural-language feedback."""
    db = db_manager.require_db()
    oid = parse_object_id(composition_id, "composition_id")
    uid = parse_object_id(user_id, "user_id")
    existing = await db.compositions.find_one({"_id": oid, "user_id": uid})
    if not existing:
        raise NotFoundError("Composition not found.")

    concepts = existing.get("concepts", [])
    target_idx = next(
        (i for i, c in enumerate(concepts) if c.get("concept_id") == payload.concept_id),
        None,
    )
    if target_idx is None:
        raise NotFoundError(f"Concept '{payload.concept_id}' not found in composition.")

    user_prompt = build_refine_user_prompt(
        concept_json=json.dumps(concepts[target_idx], indent=2),
        feedback=payload.feedback,
    )
    raw_text, _model = await groq_client.complete_json(
        system_prompt=REFINE_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.6,
        max_tokens=900,
        use_fast_model=True,
    )
    try:
        parsed = parse_json_object(raw_text)
        parsed["concept_id"] = payload.concept_id
        refined = normalize_concept(parsed, index=target_idx + 1)
    except Exception as exc:
        raise ExternalServiceError(
            message="Could not apply prompt refinement. Please try rephrasing.",
            code="AI_PARSE_ERROR",
        ) from exc

    concepts[target_idx] = refined.model_dump()
    await db.compositions.update_one({"_id": oid, "user_id": uid}, {"$set": {"concepts": concepts}})
    updated = await db.compositions.find_one({"_id": oid, "user_id": uid})
    comp = CompositionResponse(**serialize_doc(updated))

    await log_history_event(
        user_id=user_id,
        event_type="prompt_refine",
        input_summary=f"Refined {payload.concept_id}: {payload.feedback}",
        composition_id=comp.id,
        project_id=comp.project_id,
        scene_id=comp.scene_id,
        detected_emotions=[comp.emotions.primary],
        selected_prompt=refined.audio_prompt,
    )
    return comp
