"""Automated tests for multilingual multi-scene sequences."""

import re
from datetime import datetime, timezone

import pytest

_TELUGU_RE = re.compile(r"[\u0C00-\u0C7F]")

from app.ai.output_parser import normalize_concept
from app.ai.prompt_templates import (
    build_analyze_user_prompt,
    build_continuity_user_prompt,
)
from app.core.languages import (
    SUPPORTED_LANGUAGES,
    get_language_name,
    has_non_latin_script,
    is_english_audio_prompt,
)
from app.models.composition_schemas import AnalyzeRequest
from app.models.scene_schemas import (
    ContinuityPlanResponse,
    ProjectCreateRequest,
    ProjectResponse,
    ProjectUpdateRequest,
    SceneAnalysisSummary,
    SceneResponse,
    SceneSuggestRequest,
)
from app.services.scene_service import build_fallback_continuity_plan

ALL_LANGUAGES = ["en", "te", "hi", "ta", "es", "fr"]


def _make_scene(scene_id: str, order_index: int, title: str, emotion: str, bpm: int, key_sig: str) -> SceneResponse:
    now = datetime.now(timezone.utc)
    return SceneResponse(
        id=scene_id,
        project_id="p1",
        user_id="u1",
        order_index=order_index,
        title=title,
        description=f"Scene description for {title}",
        target_duration_sec=20,
        status="analyzed",
        analysis=SceneAnalysisSummary(
            composition_id=f"c_{scene_id}",
            emotions={
                "primary": emotion,
                "secondary": [],
                "sentiment": "neutral",
                "valence": 0.5,
                "arousal": 0.5,
                "confidence": 0.9,
            },
            concepts=[
                {
                    "concept_id": "c1",
                    "title": f"{title} Theme",
                    "style_label": "Score",
                    "rationale": "Fits scene",
                    "genres": ["Cinematic"],
                    "instruments": ["Piano"],
                    "musical_params": {
                        "tempo_bpm": bpm,
                        "tempo_label": "Moderate",
                        "rhythm": "Steady",
                        "intensity": "Medium",
                        "intensity_score": 5,
                        "key_signature": key_sig,
                        "time_signature": "4/4",
                    },
                    "audio_prompt": f"Cinematic piano at {bpm} BPM in {key_sig}, instrumental.",
                    "negative_prompt": "vocals, speech",
                }
            ],
        ),
        created_at=now,
        updated_at=now,
    )


@pytest.mark.parametrize("lang", ALL_LANGUAGES)
def test_schemas_accept_all_six_languages(lang: str) -> None:
    assert lang in SUPPORTED_LANGUAGES
    assert AnalyzeRequest(description="A calm misty lake at sunrise.", language=lang).language == lang
    assert ProjectCreateRequest(title="My Film", language=lang).language == lang
    assert ProjectUpdateRequest(language=lang).language == lang
    assert SceneSuggestRequest(language=lang).language == lang


def test_unsupported_languages_fall_back_to_english_without_error() -> None:
    assert AnalyzeRequest(description="A calm misty lake at sunrise.", language="xx-unsupported").language == "en"
    assert ProjectCreateRequest(title="My Film", language="de").language == "en"
    assert ProjectUpdateRequest(language="ja").language == "en"
    assert SceneSuggestRequest(language="zz").language == "en"


def test_scene_suggest_language_defaults_to_none_and_legacy_defaults_to_english() -> None:
    assert SceneSuggestRequest().language is None
    now = datetime.now(timezone.utc)
    legacy_project = ProjectResponse(
        id="p1",
        user_id="u1",
        title="Legacy Film",
        created_at=now,
        updated_at=now,
    )
    assert legacy_project.language == "en"
    legacy_plan = ContinuityPlanResponse(project_id="p1", generated_at=now)
    assert legacy_plan.language == "en"


@pytest.mark.parametrize("lang", ALL_LANGUAGES)
def test_continuity_prompt_and_fallback_support_all_six_languages(lang: str) -> None:
    prompt = build_continuity_user_prompt(
        project_title="Test Film",
        overall_mood="reflective",
        pairs_summary="Pair 1: S1 -> S2",
        language=lang,
    )
    if lang == "en":
        assert "Response Language Rules" not in prompt
    else:
        assert get_language_name(lang) in prompt
        assert "overall_arc_summary" in prompt

    s1 = _make_scene("s1", 1, "Scene One", "Calm", 72, "C major")
    s2 = _make_scene("s2", 2, "Scene Two", "Hopeful", 76, "A minor")
    plan = build_fallback_continuity_plan("p1", "Test Film", [s1, s2], language=lang)
    assert plan.language == lang
    assert len(plan.transitions) == 1
    tr = plan.transitions[0]
    assert plan.overall_arc_summary
    assert tr.transition_label
    assert tr.description
    assert tr.mixing_steps

    if lang == "en":
        assert "crossfade" in tr.description.lower()
        assert "overlap" in tr.mixing_steps[0].lower()
    elif lang in ("te", "hi", "ta"):
        assert has_non_latin_script(plan.overall_arc_summary)
        assert has_non_latin_script(tr.transition_label)
        assert has_non_latin_script(tr.description)
        assert all(has_non_latin_script(step) for step in tr.mixing_steps)
    elif lang == "es":
        assert "fundido cruzado" in tr.description.lower()
        assert "superpón" in tr.mixing_steps[0].lower()
    elif lang == "fr":
        assert "fondu enchaîné" in tr.description.lower()
        assert "superposez" in tr.mixing_steps[0].lower()


def test_user_prompt_localized_while_provider_audio_prompt_stays_english() -> None:
    raw_concept = {
        "concept_id": "c1",
        "title": "వర్షపు రాత్రి",
        "style_label": "సినిమాటిక్",
        "rationale": "ప్రశాంతమైన సన్నివేశానికి సరిపోతుంది.",
        "genres": ["Ambient"],
        "instruments": ["Piano"],
        "musical_params": {
            "tempo_bpm": 70,
            "rhythm": "Steady pulse",
            "intensity": "Low",
            "intensity_score": 3,
            "key_signature": "D minor",
        },
        "audio_prompt": "ప్రశాంతమైన పియానో సంగీతం",
        "user_prompt": "ప్రశాంతమైన వర్షపు రాత్రి కోసం మృదువైన పియానో సంగీతం",
        "negative_prompt": "శబ్దం",
    }
    concept = normalize_concept(raw_concept, index=1)
    assert _TELUGU_RE.search(concept.user_prompt or "")
    assert concept.user_prompt == "ప్రశాంతమైన వర్షపు రాత్రి కోసం మృదువైన పియానో సంగీతం"
    assert is_english_audio_prompt(concept.audio_prompt)
    assert not has_non_latin_script(concept.audio_prompt)
    assert is_english_audio_prompt(concept.negative_prompt)


def test_analyze_prompt_requests_localized_user_prompt_and_english_audio_prompt() -> None:
    prompt = build_analyze_user_prompt(
        description="Un atardecer tranquilo junto al mar.",
        rag_context="Ambient context",
        language="es",
    )
    assert "concepts[].user_prompt" in prompt
    assert "ONLY in English" in prompt


@pytest.mark.parametrize("lang", ALL_LANGUAGES)
def test_fallback_transition_localizes_key_relationship_and_unscored_emotion(lang: str) -> None:
    now = datetime.now(timezone.utc)
    s1 = _make_scene("s1", 1, "Scene One", "Calm", 72, "C major")
    s2 = _make_scene("s2", 2, "Scene Two", "Hopeful", 76, "A minor")
    plan_rel = build_fallback_continuity_plan("p1", "Test Film", [s1, s2], language=lang)
    tr_rel = plan_rel.transitions[0]
    assert tr_rel.key_relationship == "Relative major/minor"
    if lang != "en":
        assert "Relative major/minor" not in tr_rel.description
    else:
        assert "Relative major/minor" in tr_rel.description

    u1 = SceneResponse(
        id="u1", project_id="p1", user_id="u1", order_index=1,
        title="Opening", description="First unscored scene", target_duration_sec=20,
        status="not_analyzed", created_at=now, updated_at=now,
    )
    u2 = SceneResponse(
        id="u2", project_id="p1", user_id="u1", order_index=2,
        title="Ending", description="Second unscored scene", target_duration_sec=20,
        status="not_analyzed", created_at=now, updated_at=now,
    )
    plan_unscored = build_fallback_continuity_plan("p1", "Test Film", [u1, u2], language=lang)
    tr_unscored = plan_unscored.transitions[0]
    if lang != "en":
        assert "Unscored" not in tr_unscored.emotion_shift
        assert "Unscored" not in tr_unscored.description
    else:
        assert "Unscored" in tr_unscored.emotion_shift
