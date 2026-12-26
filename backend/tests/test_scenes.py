"""Unit tests for scene-wise status derivation and hydrated response schemas."""

from datetime import datetime, timezone

from app.models.scene_schemas import (
    SceneAnalysisSummary,
    SceneJobSummary,
    SceneResponse,
)
from app.services.scene_service import _derive_scene_status


def test_derive_scene_status_all_states() -> None:
    assert _derive_scene_status(False, None, False) == "not_analyzed"
    assert _derive_scene_status(True, None, False) == "analyzed"

    queued = SceneJobSummary(id="j1", status="queued", progress_pct=10)
    processing = SceneJobSummary(id="j2", status="processing", progress_pct=50)
    failed = SceneJobSummary(id="j3", status="failed", progress_pct=0, error_message="boom")
    completed = SceneJobSummary(id="j4", status="completed", progress_pct=100, track_id="t1")

    assert _derive_scene_status(True, queued, False) == "generating"
    assert _derive_scene_status(True, processing, True) == "generating"
    assert _derive_scene_status(True, failed, False) == "failed"
    assert _derive_scene_status(True, completed, True) == "completed"
    # If the linked track was later deleted, fall back to analyzed rather than completed
    assert _derive_scene_status(True, completed, False) == "analyzed"


def test_scene_response_accepts_hydrated_analysis_and_job() -> None:
    now = datetime.now(timezone.utc)
    scene = SceneResponse(
        id="s1",
        project_id="p1",
        user_id="u1",
        order_index=1,
        title="Opening Alley",
        description="Rainy neon alleyway at midnight with distant sirens.",
        target_duration_sec=15,
        status="analyzed",
        analysis=SceneAnalysisSummary(
            composition_id="c1",
            emotions={
                "primary": "Suspense",
                "secondary": ["Mystery"],
                "sentiment": "dark",
                "valence": 0.25,
                "arousal": 0.6,
                "confidence": 0.9,
            },
            concepts=[],
            suggested_title="Neon Rain",
            tags=["noir", "rain"],
        ),
        latest_job=SceneJobSummary(id="j1", status="completed", progress_pct=100, duration_sec=15),
        created_at=now,
        updated_at=now,
    )
    assert scene.status == "analyzed"
    assert scene.analysis is not None
    assert scene.analysis.emotions.primary == "Suspense"
    assert scene.target_duration_sec == 15


def test_scene_response_supports_multiple_concept_tracks_and_jobs() -> None:
    from app.models.library_schemas import TrackMetadata, TrackResponse, TrackStorageInfo

    now = datetime.now(timezone.utc)
    def _track(cid: str, tid: str) -> TrackResponse:
        return TrackResponse(
            id=tid,
            user_id="u1",
            composition_id="comp1",
            concept_id=cid,
            project_id="p1",
            scene_id="s1",
            title=f"Track {cid}",
            prompt_used=f"Prompt {cid}",
            storage=TrackStorageInfo(file_id=f"file_{cid}", file_size_bytes=12345),
            metadata=TrackMetadata(
                duration_sec=15,
                bpm=90,
                key_signature="D minor",
                time_signature="4/4",
                intensity="Medium",
                intensity_score=5,
                primary_emotion="Suspense",
                genres=["Jazz Noir"],
                instruments=["Trumpet"],
                provider="mock",
            ),
            stream_url=f"/api/v1/audio/{tid}/stream?token=x",
            download_url=f"/api/v1/audio/{tid}/download?token=x",
            created_at=now,
            updated_at=now,
        )

    scene = SceneResponse(
        id="s1",
        project_id="p1",
        user_id="u1",
        order_index=1,
        title="Opening Alley",
        description="Rainy neon alleyway at midnight.",
        target_duration_sec=15,
        status="completed",
        concept_tracks={"c1": _track("c1", "t1"), "c2": _track("c2", "t2"), "c3": _track("c3", "t3")},
        concept_jobs={
            "c1": SceneJobSummary(id="j1", status="completed", progress_pct=100, concept_id="c1", track_id="t1"),
            "c2": SceneJobSummary(id="j2", status="completed", progress_pct=100, concept_id="c2", track_id="t2"),
            "c3": SceneJobSummary(id="j3", status="completed", progress_pct=100, concept_id="c3", track_id="t3"),
        },
        created_at=now,
        updated_at=now,
    )
    assert set(scene.concept_tracks.keys()) == {"c1", "c2", "c3"}
    assert len({t.storage.file_id for t in scene.concept_tracks.values()}) == 3
    assert set(scene.concept_jobs.keys()) == {"c1", "c2", "c3"}


def _make_analyzed_scene(
    scene_id: str,
    order_index: int,
    title: str,
    emotion: str,
    bpm: int,
    key_signature: str,
    energy: int,
    instruments: list[str],
    transition_note: str = "",
) -> SceneResponse:
    now = datetime.now(timezone.utc)
    return SceneResponse(
        id=scene_id,
        project_id="p1",
        user_id="u1",
        order_index=order_index,
        title=title,
        description=f"Description for {title}",
        target_duration_sec=20,
        transition_note=transition_note,
        latest_composition_id=f"comp_{scene_id}",
        status="analyzed",
        analysis=SceneAnalysisSummary(
            composition_id=f"comp_{scene_id}",
            emotions={
                "primary": emotion,
                "secondary": [],
                "sentiment": "neutral",
                "valence": 0.5,
                "arousal": energy / 10.0,
                "confidence": 0.9,
            },
            concepts=[
                {
                    "concept_id": "c1",
                    "title": f"{title} Theme",
                    "style_label": "Score",
                    "rationale": "Fits scene",
                    "genres": ["Cinematic"],
                    "instruments": instruments,
                    "musical_params": {
                        "tempo_bpm": bpm,
                        "tempo_label": "Moderate",
                        "rhythm": "Steady",
                        "intensity": "Medium",
                        "intensity_score": energy,
                        "key_signature": key_signature,
                        "time_signature": "4/4",
                    },
                    "audio_prompt": "Test prompt",
                    "negative_prompt": "vocals",
                }
            ],
        ),
        created_at=now,
        updated_at=now,
    )


def test_fallback_continuity_plan_orders_scenes_and_selects_transitions() -> None:
    from app.services.scene_service import build_fallback_continuity_plan

    s3 = _make_analyzed_scene("s3", 3, "Rooftop Chase", "Urgency", 132, "E minor", 9, ["Taiko", "Synth Bass"])
    s1 = _make_analyzed_scene("s1", 1, "Silent Orbit", "Awe", 64, "A minor", 3, ["Synth Pad", "Felt Piano"])
    s2 = _make_analyzed_scene("s2", 2, "Rainy Alley", "Suspense", 68, "C major", 4, ["Felt Piano", "Muted Trumpet"])
    s4 = _make_analyzed_scene(
        "s4", 4, "Quiet Ending", "Relief", 70, "C major", 3, ["Felt Piano"], transition_note="Fade out gently"
    )
    # Pass intentionally out of order to verify sorting by order_index
    plan = build_fallback_continuity_plan("p1", "Test Film", [s3, s1, s4, s2])
    assert plan.source == "fallback"
    assert len(plan.transitions) == 3

    # s1 (A minor, 64 BPM, E3) -> s2 (C major, 68 BPM, E4): relative major/minor => crossfade
    t1 = plan.transitions[0]
    assert (t1.from_scene_id, t1.to_scene_id) == ("s1", "s2")
    assert t1.transition_type == "crossfade"
    assert t1.key_relationship == "Relative major/minor"
    assert "Felt Piano" in t1.shared_instruments
    assert t1.bpm_delta == 4

    # s2 (E4) -> s3 (E9): energy delta +5 => energy_shift
    t2 = plan.transitions[1]
    assert (t2.from_scene_id, t2.to_scene_id) == ("s2", "s3")
    assert t2.transition_type == "energy_shift"
    assert t2.energy_delta == 5
    assert t2.bpm_delta == 64

    # s3 (E9) -> s4 (E3): energy delta -6 => energy_shift
    t3 = plan.transitions[2]
    assert (t3.from_scene_id, t3.to_scene_id) == ("s3", "s4")
    assert t3.transition_type == "energy_shift"


def test_fallback_continuity_plan_handles_tempo_fade_and_silence_rules() -> None:
    from app.services.scene_service import build_fallback_continuity_plan

    a = _make_analyzed_scene("a", 1, "Walk", "Calm", 80, "D minor", 5, ["Guitar"])
    b = _make_analyzed_scene("b", 2, "Sprint", "Excitement", 118, "F# major", 7, ["Drums"], transition_note="Brief silence before drop")
    c = _make_analyzed_scene("c", 3, "Outro", "Peace", 72, "C major", 5, ["Piano"])
    plan = build_fallback_continuity_plan("p1", "Rules Test", [a, b, c])
    assert plan.transitions[0].transition_type == "tempo_ramp"
    assert plan.transitions[1].transition_type == "silence_break"


def test_fallback_continuity_plan_single_scene_returns_empty() -> None:
    from app.services.scene_service import build_fallback_continuity_plan

    s1 = _make_analyzed_scene("s1", 1, "Only Scene", "Calm", 70, "C major", 3, ["Piano"])
    plan = build_fallback_continuity_plan("p1", "Solo", [s1])
    assert plan.transitions == []
    assert "at least two scenes" in plan.overall_arc_summary.lower()
