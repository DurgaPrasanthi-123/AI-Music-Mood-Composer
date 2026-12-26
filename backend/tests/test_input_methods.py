"""Unit tests for Phase 1 multi-input preference validation and prompt forwarding."""

import pytest
from pydantic import ValidationError

from app.ai.prompt_templates import build_analyze_user_prompt
from app.models.composition_schemas import AnalyzeRequest, CompositionPreferences


def test_composition_preferences_tempo_and_intensity_defaults_and_bounds() -> None:
    defaults = CompositionPreferences()
    assert defaults.preferred_tempo_bpm is None
    assert defaults.preferred_intensity is None

    valid = CompositionPreferences(
        preferred_genre="Synthwave",
        preferred_instruments=["Analog Synth Pad", "Felt Piano"],
        preferred_tempo_bpm=128,
        preferred_intensity=8,
        duration_sec=30,
    )
    assert valid.preferred_tempo_bpm == 128
    assert valid.preferred_intensity == 8

    with pytest.raises(ValidationError):
        CompositionPreferences(preferred_tempo_bpm=39)
    with pytest.raises(ValidationError):
        CompositionPreferences(preferred_tempo_bpm=201)
    with pytest.raises(ValidationError):
        CompositionPreferences(preferred_intensity=0)
    with pytest.raises(ValidationError):
        CompositionPreferences(preferred_intensity=11)


def test_analyze_request_input_source_backward_compatible() -> None:
    legacy = AnalyzeRequest(description="A quiet rainy alleyway at midnight.")
    assert legacy.input_source == "text"

    mood = AnalyzeRequest(
        description="A calm and nostalgic scene set in a cozy café.",
        input_source="mood",
        desired_mood_hint="calm, nostalgic",
        preferences=CompositionPreferences(preferred_intensity=4),
    )
    assert mood.input_source == "mood"
    assert mood.preferences.preferred_intensity == 4

    guided = AnalyzeRequest(
        description="Create a Lo-Fi Hip-Hop background composition.",
        input_source="guided",
        preferences=CompositionPreferences(
            preferred_genre="Lo-Fi Hip-Hop",
            preferred_instruments=["Rhodes"],
            preferred_tempo_bpm=82,
            preferred_intensity=3,
        ),
    )
    assert guided.input_source == "guided"
    assert guided.preferences.preferred_tempo_bpm == 82


def test_prompt_template_includes_tempo_and_intensity_hints() -> None:
    prompt = build_analyze_user_prompt(
        description="A hopeful sunrise scene.",
        rag_context="Sample RAG context.",
        preferred_genre="Neo-Classical",
        preferred_instruments=["Felt Piano", "Cello"],
        preferred_tempo_bpm=78,
        preferred_intensity=6,
    )
    assert "78 BPM" in prompt
    assert "6/10" in prompt
    assert "Neo-Classical" in prompt
    assert "Felt Piano, Cello" in prompt

    plain = build_analyze_user_prompt(description="Simple scene.", rag_context="ctx")
    assert "Target tempo around" not in plain
    assert "Target emotional energy/intensity around" not in plain
