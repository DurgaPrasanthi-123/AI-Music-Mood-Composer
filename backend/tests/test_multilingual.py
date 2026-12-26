"""Unit and API tests for Phase 4: Multilingual Support."""

import io
import json
from unittest.mock import AsyncMock, PropertyMock, patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.ai.groq_client import GroqLLMClient
from app.ai.output_parser import normalize_concept, parse_composition_payload
from app.ai.prompt_templates import build_analyze_user_prompt
from app.api.dependencies import get_current_user
from app.core.languages import (
    SUPPORTED_LANGUAGES,
    has_non_latin_script,
    is_english_audio_prompt,
    normalize_language,
)
from app.main import app
from app.models.auth_schemas import UserPublic
from app.models.composition_schemas import AnalyzeRequest, CompositionMetadata
from app.rag.retriever import _tokenize, normalize_query_for_rag
from app.services.image_analysis_service import (
    localize_image_description,
    validate_and_analyze_image,
)


def _make_png(color=(30, 50, 120)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


@pytest.mark.parametrize("lang", ["en", "te", "hi", "ta", "es", "fr"])
def test_all_six_supported_languages_accepted(lang: str) -> None:
    req = AnalyzeRequest(description="A calm misty lake at sunrise with soft breeze.", language=lang)
    assert req.language == lang
    assert normalize_language(lang) == lang
    assert lang in SUPPORTED_LANGUAGES


def test_omitted_language_defaults_to_english_backward_compatible() -> None:
    req = AnalyzeRequest(description="A quiet rainy street scene at midnight.")
    assert req.language == "en"
    meta = CompositionMetadata(suggested_title="Midnight Rain")
    assert meta.language == "en"
    assert normalize_language(None) == "en"
    assert normalize_language("unknown-xx") == "en"


def test_unicode_tokenizer_preserves_telugu_hindi_tamil() -> None:
    te_tokens = _tokenize("వర్షం రాత్రి ప్రశాంతమైన పియానో సంగీతం")
    hi_tokens = _tokenize("बारिश की रात में शांत पियानो संगीत")
    ta_tokens = _tokenize("மழை இரவில் அமைதியான பியானோ இசை")
    es_tokens = _tokenize("música suave de noche lluviosa")

    assert any(has_non_latin_script(t) for t in te_tokens)
    assert any(has_non_latin_script(t) for t in hi_tokens)
    assert any(has_non_latin_script(t) for t in ta_tokens)
    assert "música" in es_tokens


def test_english_only_audio_prompt_guard_replaces_non_english() -> None:
    # Telugu audio_prompt must be replaced with English fallback
    raw_te = {
        "concept_id": "c1",
        "title": "వర్షపు రాత్రి",
        "style_label": "లో-ఫై",
        "rationale": "ప్రశాంతమైన వాతావరణం కోసం.",
        "genres": ["Lo-Fi", "Ambient"],
        "instruments": ["Felt Piano", "Vinyl Crackle"],
        "musical_params": {
            "tempo_bpm": 74,
            "rhythm": "నిశ్శబ్ద బీట్",
            "intensity": "Low",
            "intensity_score": 3,
            "key_signature": "D minor",
        },
        "audio_prompt": "ప్రశాంతమైన వర్షపు రాత్రి కోసం పియానో సంగీతం",
        "negative_prompt": "డ్రమ్స్, శబ్దం",
    }
    concept = normalize_concept(raw_te, index=1)
    assert concept.title == "వర్షపు రాత్రి"
    assert is_english_audio_prompt(concept.audio_prompt)
    assert not has_non_latin_script(concept.audio_prompt)
    assert "74 BPM" in concept.audio_prompt
    assert "D minor" in concept.audio_prompt
    assert is_english_audio_prompt(concept.negative_prompt)

    # Spanish prose-heavy prompt also replaced
    raw_es = dict(raw_te)
    raw_es["audio_prompt"] = "Una música suave con la lluvia para la noche en la ciudad con piano"
    concept_es = normalize_concept(raw_es, index=2)
    assert is_english_audio_prompt(concept_es.audio_prompt)


def test_prompt_template_includes_multilingual_and_english_prompt_rules() -> None:
    prompt_te = build_analyze_user_prompt(
        description="వర్షం పడుతున్న రాత్రి",
        rag_context="Lo-fi rain context",
        language="te",
    )
    assert "Telugu" in prompt_te
    assert "తెలుగు" in prompt_te
    assert "ONLY in English" in prompt_te

    prompt_en = build_analyze_user_prompt(
        description="Rainy night street",
        rag_context="Lo-fi rain context",
        language="en",
    )
    assert "Response Language Rules" not in prompt_en


@pytest.mark.asyncio
async def test_rag_query_normalization_and_graceful_fallback() -> None:
    # English query bypasses Groq
    unchanged = await normalize_query_for_rag("calm rainy jazz night", language="en")
    assert unchanged == "calm rainy jazz night"

    # Mocked Groq success for Telugu
    fake_json = json.dumps({"english_query": "rainy night melancholic piano calm"})
    with patch.object(GroqLLMClient, "is_configured", new_callable=PropertyMock, return_value=True), patch(
        "app.ai.groq_client.groq_client.complete_json",
        new=AsyncMock(return_value=(fake_json, "openai/gpt-oss-20b")),
    ):
        normalized = await normalize_query_for_rag("వర్షపు రాత్రి ప్రశాంతమైన పియానో", language="te")
        assert normalized == "rainy night melancholic piano calm"

    # Graceful fallback when Groq fails
    original = "बारिश की रात में उदास संगीत"
    with patch.object(GroqLLMClient, "is_configured", new_callable=PropertyMock, return_value=True), patch(
        "app.ai.groq_client.groq_client.complete_json",
        new=AsyncMock(side_effect=RuntimeError("Groq timeout")),
    ):
        fallback = await normalize_query_for_rag(original, language="hi")
        assert fallback == original


def test_parse_composition_payload_preserves_language_metadata() -> None:
    payload = json.dumps(
        {
            "emotions": {"primary": "शांति", "secondary": ["उम्मीद"], "sentiment": "serene"},
            "concepts": [
                {
                    "concept_id": "c1",
                    "title": "प्रातःकाल",
                    "style_label": "Ambient",
                    "rationale": "शांत सुबह के लिए उपयुक्त।",
                    "genres": ["Ambient"],
                    "instruments": ["Felt Piano"],
                    "musical_params": {
                        "tempo_bpm": 68,
                        "intensity": "Low",
                        "intensity_score": 3,
                        "key_signature": "C major",
                    },
                    "audio_prompt": "Calm ambient felt piano at 68 BPM in C major, soft pads, instrumental.",
                }
            ],
            "metadata": {"suggested_title": "शांत सवेरा", "tags": ["शांत"]},
        }
    )
    emotions, concepts, metadata = parse_composition_payload(
        raw_text=payload,
        model_used="openai/gpt-oss-120b",
        embedding_model="all-MiniLM-L6-v2",
        rag_mode="faiss",
        language="hi",
    )
    assert emotions.primary == "शांति"
    assert metadata.language == "hi"
    assert is_english_audio_prompt(concepts[0].audio_prompt)


@pytest.mark.asyncio
@pytest.mark.parametrize("lang", ["en", "te", "hi", "ta", "es", "fr"])
async def test_image_description_localization_fallback_all_languages(lang: str) -> None:
    base = validate_and_analyze_image(
        _make_png((20, 40, 100)), filename="night.png", user_note="Test note", language=lang
    )
    with patch.object(GroqLLMClient, "is_configured", new_callable=PropertyMock, return_value=False):
        localized = await localize_image_description(base, language=lang, user_note="Test note")
    assert localized["language"] == lang
    assert localized["brightness"] == base["brightness"]
    assert localized["mood_tags"] == base["mood_tags"]
    assert localized["dominant_colors"] == base["dominant_colors"]
    assert "Test note" in localized["suggested_description"]
    if lang in ("te", "hi", "ta"):
        assert has_non_latin_script(localized["suggested_description"])


def test_analyze_image_api_accepts_language_field() -> None:
    def _fake_user() -> UserPublic:
        return UserPublic(id="000000000000000000000001", name="Tester", email="test@example.com")

    app.dependency_overrides[get_current_user] = _fake_user
    try:
        client = TestClient(app)
        with patch.object(GroqLLMClient, "is_configured", new_callable=PropertyMock, return_value=False):
            resp = client.post(
                "/api/v1/compose/analyze-image",
                files={"file": ("scene.png", _make_png((220, 140, 60)), "image/png")},
                data={"user_note": "Sunset mood", "language": "te"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["language"] == "te"
        assert has_non_latin_script(body["suggested_description"])
        assert "dominant_colors" in body
        assert "mood_tags" in body
    finally:
        app.dependency_overrides.pop(get_current_user, None)
