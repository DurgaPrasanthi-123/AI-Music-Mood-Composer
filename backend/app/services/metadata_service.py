"""Metadata generation and JSON/CSV export helpers for compositions and tracks."""

import csv
import io
import json
from typing import Any, Dict

from app.models.composition_schemas import CompositionResponse


def build_track_metadata(
    composition_doc: dict,
    concept: dict,
    duration_sec: int,
    provider_name: str,
) -> Dict[str, Any]:
    """Assemble standardized creative + technical metadata for a generated track."""
    emotions = composition_doc.get("emotions", {})
    params = concept.get("musical_params", {})
    return {
        "duration_sec": int(duration_sec),
        "bpm": int(params.get("tempo_bpm", 90)),
        "key_signature": params.get("key_signature", "A minor"),
        "time_signature": params.get("time_signature", "4/4"),
        "intensity": params.get("intensity", "Medium"),
        "intensity_score": int(params.get("intensity_score", 5)),
        "primary_emotion": emotions.get("primary", "Reflective"),
        "secondary_emotions": emotions.get("secondary", []),
        "genres": concept.get("genres", []),
        "instruments": concept.get("instruments", []),
        "provider": provider_name,
        "ai_generated": True,
        "attribution": "Generated with AI Music Mood and Scene Composer",
    }


def export_composition_json(composition: CompositionResponse) -> str:
    """Serialize composition metadata and concepts as pretty JSON."""
    payload = composition.model_dump(mode="json")
    return json.dumps(payload, indent=2, ensure_ascii=False)


def export_composition_csv(composition: CompositionResponse) -> str:
    """Serialize composition concepts and metadata into a flat CSV table."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "composition_id",
            "suggested_title",
            "primary_emotion",
            "secondary_emotions",
            "sentiment",
            "valence",
            "arousal",
            "concept_id",
            "concept_title",
            "style_label",
            "genres",
            "instruments",
            "tempo_bpm",
            "tempo_label",
            "rhythm",
            "intensity",
            "intensity_score",
            "key_signature",
            "time_signature",
            "audio_prompt",
            "negative_prompt",
            "tags",
            "use_cases",
            "model_used",
            "created_at",
        ]
    )
    for concept in composition.concepts:
        mp = concept.musical_params
        writer.writerow(
            [
                composition.id,
                composition.metadata.suggested_title,
                composition.emotions.primary,
                "; ".join(composition.emotions.secondary),
                composition.emotions.sentiment,
                composition.emotions.valence,
                composition.emotions.arousal,
                concept.concept_id,
                concept.title,
                concept.style_label,
                "; ".join(concept.genres),
                "; ".join(concept.instruments),
                mp.tempo_bpm,
                mp.tempo_label,
                mp.rhythm,
                mp.intensity,
                mp.intensity_score,
                mp.key_signature,
                mp.time_signature,
                concept.audio_prompt,
                concept.negative_prompt,
                "; ".join(composition.metadata.tags),
                "; ".join(composition.metadata.use_cases),
                composition.metadata.model_used,
                composition.created_at.isoformat(),
            ]
        )
    return buf.getvalue()
