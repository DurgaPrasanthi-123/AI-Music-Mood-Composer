"""Unit and API tests for Phase 3 in-memory image upload & visual mood analysis."""

import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.api.dependencies import get_current_user
from app.core.exceptions import AppError
from app.main import app
from app.models.auth_schemas import UserPublic
from app.services.image_analysis_service import MAX_IMAGE_BYTES, validate_and_analyze_image


def _make_png(rgb_array: np.ndarray) -> bytes:
    img = Image.fromarray(rgb_array.astype(np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_dark_cool_image_analysis() -> None:
    arr = np.zeros((64, 64, 3), dtype=np.uint8)
    arr[:, :] = (15, 25, 70)
    res = validate_and_analyze_image(_make_png(arr), filename="night.png", content_type="image/png")
    assert res["format"] == "png"
    assert res["brightness"] < 0.3
    assert res["warmth"] < -0.08
    assert "Dark" in res["mood_tags"]
    assert "Cool" in res["mood_tags"]
    assert len(res["dominant_colors"]) >= 1
    assert res["dominant_colors"][0].startswith("#")


def test_warm_bright_vivid_image_analysis() -> None:
    arr = np.zeros((64, 64, 3), dtype=np.uint8)
    arr[:, :] = (250, 175, 45)
    res = validate_and_analyze_image(
        _make_png(arr),
        filename="sunset.png",
        content_type="image/png",
        user_note="Golden beach intro",
    )
    assert res["brightness"] > 0.65
    assert res["warmth"] > 0.2
    assert "Bright" in res["mood_tags"]
    assert "Warm" in res["mood_tags"]
    assert res["suggested_description"].startswith("Golden beach intro.")


def test_high_contrast_image_analysis() -> None:
    arr = np.zeros((64, 64, 3), dtype=np.uint8)
    arr[:, :32] = (5, 5, 5)
    arr[:, 32:] = (250, 250, 250)
    res = validate_and_analyze_image(_make_png(arr), filename="bw.png", content_type="image/png")
    assert res["contrast"] > 0.4
    assert "High-Contrast" in res["mood_tags"]


def test_rejects_invalid_and_oversized_images() -> None:
    with pytest.raises(AppError) as exc_ext:
        validate_and_analyze_image(b"hello", filename="notes.txt", content_type="text/plain")
    assert exc_ext.value.code == "UNSUPPORTED_IMAGE_FORMAT"

    with pytest.raises(AppError) as exc_corrupt:
        validate_and_analyze_image(b"not-a-real-png", filename="fake.png", content_type="image/png")
    assert exc_corrupt.value.code == "INVALID_IMAGE"

    with pytest.raises(AppError) as exc_empty:
        validate_and_analyze_image(b"", filename="empty.png", content_type="image/png")
    assert exc_empty.value.code == "EMPTY_IMAGE"

    oversized = b"\x89PNG" + b"0" * (MAX_IMAGE_BYTES + 10)
    with pytest.raises(AppError) as exc_big:
        validate_and_analyze_image(oversized, filename="huge.png", content_type="image/png")
    assert exc_big.value.code == "IMAGE_TOO_LARGE"


def test_analyze_image_api_endpoint() -> None:
    async def _fake_user() -> UserPublic:
        return UserPublic(id="u_test", name="Tester", email="test@example.com")

    app.dependency_overrides[get_current_user] = _fake_user
    try:
        client = TestClient(app)
        arr = np.zeros((48, 48, 3), dtype=np.uint8)
        arr[:, :] = (240, 120, 40)
        png = _make_png(arr)

        resp = client.post(
            "/api/v1/compose/analyze-image",
            files={"file": ("warm.png", png, "image/png")},
            data={"user_note": "Autumn forest scene"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "Warm" in body["mood_tags"]
        assert body["dominant_colors"][0].startswith("#")
        assert body["suggested_description"].startswith("Autumn forest scene.")

        bad_resp = client.post(
            "/api/v1/compose/analyze-image",
            files={"file": ("bad.png", b"corrupt", "image/png")},
        )
        assert bad_resp.status_code == 400
        assert bad_resp.json()["error"]["code"] == "INVALID_IMAGE"
    finally:
        app.dependency_overrides.pop(get_current_user, None)
