"""Verify Groq JSON response parsing, fence stripping, and clamping."""

from app.ai.output_parser import parse_composition_payload


def test_parse_composition_with_markdown_fences_and_clamping() -> None:
    raw = """```json
    {
      "emotions": {
        "primary": "Suspense",
        "secondary": ["Mystery", "Dread"],
        "sentiment": "dark",
        "valence": -0.4,
        "arousal": 1.5,
        "confidence": 0.92
      },
      "concepts": [
        {
          "concept_id": "c1",
          "title": "Neon Shadow",
          "style_label": "Jazz Noir",
          "rationale": "Fits the rainy detective scene.",
          "genres": ["Jazz Noir", "Dark Ambient"],
          "instruments": ["Muted Trumpet", "Upright Bass"],
          "musical_params": {
            "tempo_bpm": 18,
            "tempo_label": "Slow",
            "rhythm": "Swung brushed snare",
            "intensity": "INVALID_VALUE",
            "intensity_score": 14,
            "key_signature": "C minor",
            "time_signature": "4/4"
          },
          "audio_prompt": "Slow moody jazz noir instrumental with muted trumpet and rain ambience."
        }
      ],
      "metadata": {
        "suggested_title": "Wet Pavement Shadows",
        "tags": ["noir", "rain", "jazz"]
      }
    }
    ```"""

    emotions, concepts, meta = parse_composition_payload(
        raw_text=raw,
        model_used="openai/gpt-oss-120b",
        embedding_model="all-MiniLM-L6-v2",
        rag_mode="lexical_fallback",
    )
    assert emotions.primary == "Suspense"
    assert emotions.valence == 0.0
    assert emotions.arousal == 1.0
    assert len(concepts) == 1
    assert concepts[0].musical_params.tempo_bpm == 40
    assert concepts[0].musical_params.intensity_score == 10
    assert concepts[0].musical_params.intensity == "High"
    assert meta.suggested_title == "Wet Pavement Shadows"
