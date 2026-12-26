"""In-memory visual mood and color analysis using Pillow and NumPy (zero paid APIs, no storage).

Extracts brightness, warmth, saturation, contrast, dominant HEX colors, and derived visual
mood tags. Does NOT perform object or activity recognition from color analysis alone.
"""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List

import numpy as np
from PIL import Image, UnidentifiedImageError

from app.core.exceptions import AppError
from app.core.languages import normalize_language

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def _rgb_to_hex(rgb: np.ndarray) -> str:
    r, g, b = (int(max(0, min(255, round(float(c))))) for c in rgb)
    return f"#{r:02x}{g:02x}{b:02x}"


def _extract_dominant_colors(img: Image.Image, max_colors: int = 5) -> List[str]:
    """Extract up to `max_colors` dominant HEX colors using Pillow adaptive quantization."""
    small = img.copy()
    small.thumbnail((128, 128))
    quantized = small.convert("P", palette=Image.Palette.ADAPTIVE, colors=max_colors)
    palette = quantized.getpalette() or []
    color_counts = quantized.getcolors(maxcolors=128 * 128) or []
    color_counts.sort(key=lambda pair: pair[0], reverse=True)

    hexes: List[str] = []
    for _count, pal_idx in color_counts[:max_colors]:
        base = pal_idx * 3
        if base + 2 < len(palette):
            hex_code = f"#{palette[base]:02x}{palette[base + 1]:02x}{palette[base + 2]:02x}"
            if hex_code not in hexes:
                hexes.append(hex_code)
    return hexes


def _derive_mood_tags(
    brightness: float,
    warmth: float,
    saturation: float,
    contrast: float,
) -> List[str]:
    tags: List[str] = []

    if brightness < 0.34:
        tags.append("Dark")
    elif brightness > 0.68:
        tags.append("Bright")

    if warmth > 0.08:
        tags.append("Warm")
    elif warmth < -0.08:
        tags.append("Cool")

    if saturation < 0.25:
        tags.append("Muted")
    elif saturation > 0.55:
        tags.append("Vivid")

    if contrast > 0.24:
        tags.append("High-Contrast")

    # Derived atmospheric mood descriptors based strictly on color/lighting balance
    if brightness < 0.42 and (warmth <= 0.04 or contrast > 0.20):
        tags.append("Mysterious")
    if brightness >= 0.45 and saturation < 0.48 and contrast < 0.22:
        tags.append("Peaceful")
    if saturation > 0.52 and (contrast > 0.20 or brightness > 0.50):
        tags.append("Energetic")

    if not tags:
        tags.append("Balanced")

    return list(dict.fromkeys(tags))[:6]


def _build_suggested_description(
    brightness: float,
    warmth: float,
    saturation: float,
    contrast: float,
    mood_tags: List[str],
    dominant_colors: List[str],
    user_note: str = "",
) -> str:
    if brightness < 0.34:
        light_desc = "dim, low-light"
    elif brightness > 0.68:
        light_desc = "bright, airy"
    else:
        light_desc = "moderately lit"

    if warmth > 0.08:
        temp_desc = "warm-toned"
    elif warmth < -0.08:
        temp_desc = "cool-toned"
    else:
        temp_desc = "neutral-toned"

    if saturation < 0.25:
        sat_desc = "soft, muted colors"
    elif saturation > 0.55:
        sat_desc = "vivid, saturated colors"
    else:
        sat_desc = "balanced colors"

    contrast_desc = (
        "strong light-and-shadow contrast"
        if contrast > 0.24
        else "smooth, gentle tonal contrast"
    )
    palette_str = ", ".join(dominant_colors[:3])
    mood_str = ", ".join(t.lower() for t in mood_tags[:4])

    base = (
        f"A {light_desc}, {temp_desc} visual atmosphere with {sat_desc} and {contrast_desc}"
        f"{f' (dominant palette: {palette_str})' if palette_str else ''}. "
        f"Suggested musical mood direction: {mood_str}."
    )
    note = (user_note or "").strip()
    if note:
        return f"{note.rstrip('.')}. {base}"
    return base


def _localized_fallback_description(
    language: str,
    brightness: float,
    warmth: float,
    saturation: float,
    contrast: float,
    mood_tags: List[str],
    dominant_colors: List[str],
    user_note: str = "",
) -> str:
    """Deterministic localized fallback description derived strictly from color/lighting metrics."""
    palette_str = ", ".join(dominant_colors[:3])
    mood_str = ", ".join(t.lower() for t in mood_tags[:4])
    b_pct = round(brightness * 100)
    c_pct = round(contrast * 100)
    s_pct = round(saturation * 100)

    if language == "te":
        tone = "వెచ్చని" if warmth > 0.08 else ("చల్లని" if warmth < -0.08 else "సమతుల్య")
        body = (
            f"ప్రకాశం {b_pct}%, సంతృప్తి {s_pct}%, కాంట్రాస్ట్ {c_pct}% తో {tone} రంగు వాతావరణం "
            f"(ప్రధాన రంగులు: {palette_str}). సూచించిన సంగీత భావన: {mood_str}."
        )
    elif language == "hi":
        tone = "गर्म" if warmth > 0.08 else ("ठंडा" if warmth < -0.08 else "संतुलित")
        body = (
            f"चमक {b_pct}%, संतृप्ति {s_pct}%, कॉन्ट्रास्ट {c_pct}% के साथ {tone} रंग वातावरण "
            f"(प्रमुख रंग: {palette_str})। सुझाया गया संगीत मूड: {mood_str}।"
        )
    elif language == "ta":
        tone = "வெப்பமான" if warmth > 0.08 else ("குளிர்ந்த" if warmth < -0.08 else "சமநிலையான")
        body = (
            f"பிரகாசம் {b_pct}%, செறிவு {s_pct}%, மாறுபாடு {c_pct}% கொண்ட {tone} வண்ணச் சூழல் "
            f"(முக்கிய வண்ணங்கள்: {palette_str}). பரிந்துரைக்கப்பட்ட இசை மனநிலை: {mood_str}."
        )
    elif language == "es":
        tone = "cálido" if warmth > 0.08 else ("frío" if warmth < -0.08 else "neutro")
        body = (
            f"Atmósfera visual de tono {tone} con brillo {b_pct}%, saturación {s_pct}% y contraste {c_pct}% "
            f"(paleta dominante: {palette_str}). Dirección musical sugerida: {mood_str}."
        )
    elif language == "fr":
        tone = "chaude" if warmth > 0.08 else ("froide" if warmth < -0.08 else "neutre")
        body = (
            f"Atmosphère visuelle à tonalité {tone} avec luminosité {b_pct}%, saturation {s_pct}% et contraste {c_pct}% "
            f"(palette dominante : {palette_str}). Direction musicale suggérée : {mood_str}."
        )
    else:
        return _build_suggested_description(
            brightness, warmth, saturation, contrast, mood_tags, dominant_colors, user_note
        )

    note = (user_note or "").strip()
    return f"{note.rstrip('.')}. {body}" if note else body


async def localize_image_description(
    result: Dict[str, Any],
    language: str = "en",
    user_note: str = "",
) -> Dict[str, Any]:
    """Localize only the objective suggested_description into the selected language."""
    lang_code = normalize_language(language)
    updated = dict(result)
    updated["language"] = lang_code
    if lang_code == "en":
        return updated

    try:
        from app.ai.groq_client import groq_client
        from app.ai.output_parser import parse_json_object
        from app.ai.prompt_templates import build_image_description_prompt

        if groq_client.is_configured:
            raw, _model = await groq_client.complete_json(
                system_prompt="You rewrite objective color-and-lighting mood descriptions accurately. Return JSON only.",
                user_prompt=build_image_description_prompt(
                    english_description=result["suggested_description"],
                    language=lang_code,
                    user_note=user_note,
                ),
                temperature=0.3,
                max_tokens=700,
                use_fast_model=True,
            )
            parsed = parse_json_object(raw)
            localized = str(parsed.get("suggested_description") or "").strip()
            if localized:
                updated["suggested_description"] = localized
                updated["description_localized_via"] = "groq"
                return updated
    except Exception as exc:
        logger.warning(
            "Image description localization via Groq failed for '%s' (%s). Using template fallback.",
            lang_code,
            exc.__class__.__name__,
        )

    updated["suggested_description"] = _localized_fallback_description(
        language=lang_code,
        brightness=result["brightness"],
        warmth=result["warmth"],
        saturation=result["saturation"],
        contrast=result["contrast"],
        mood_tags=result["mood_tags"],
        dominant_colors=result["dominant_colors"],
        user_note=user_note,
    )
    updated["description_localized_via"] = "fallback_template"
    return updated


def validate_and_analyze_image(
    file_bytes: bytes,
    filename: str = "",
    content_type: str = "",
    user_note: str = "",
    language: str = "en",
) -> Dict[str, Any]:
    """Validate uploaded image bytes and extract visual mood characteristics in memory."""
    if not file_bytes:
        raise AppError(
            message="Uploaded image file is empty.",
            code="EMPTY_IMAGE",
            status_code=400,
        )
    if len(file_bytes) > MAX_IMAGE_BYTES:
        raise AppError(
            message="Image file exceeds the 5 MB maximum upload size.",
            code="IMAGE_TOO_LARGE",
            status_code=400,
        )

    lower_name = (filename or "").lower()
    if lower_name and not any(lower_name.endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise AppError(
            message="Unsupported image format. Please upload a JPG, JPEG, PNG, or WebP file.",
            code="UNSUPPORTED_IMAGE_FORMAT",
            status_code=400,
        )

    # Verify actual binary image header and content (guards against renamed non-images)
    try:
        with Image.open(io.BytesIO(file_bytes)) as check_img:
            img_format = (check_img.format or "").upper()
            check_img.verify()
        if img_format not in ALLOWED_FORMATS:
            raise AppError(
                message="Unsupported image format. Please upload a JPG, JPEG, PNG, or WebP file.",
                code="UNSUPPORTED_IMAGE_FORMAT",
                status_code=400,
            )
        with Image.open(io.BytesIO(file_bytes)) as img:
            width, height = img.size
            rgb_img = img.convert("RGB")
            work_img = rgb_img.copy()
            work_img.thumbnail((256, 256))
    except AppError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise AppError(
            message="Uploaded file is corrupted or not a valid image.",
            code="INVALID_IMAGE",
            status_code=400,
        ) from exc

    arr = np.asarray(work_img, dtype=np.float32) / 255.0
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    # Perceptual luminance (Rec. 709)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    brightness = round(float(np.mean(luminance)), 3)
    contrast = round(float(np.std(luminance)), 3)

    # Warmth: positive = warm reds/oranges, negative = cool blues
    warmth = round(float(np.mean(r - b)), 3)

    # HSV saturation
    c_max = np.max(arr, axis=2)
    c_min = np.min(arr, axis=2)
    delta = c_max - c_min
    sat_map = np.where(c_max > 1e-5, delta / np.maximum(c_max, 1e-5), 0.0)
    saturation = round(float(np.mean(sat_map)), 3)

    dominant_colors = _extract_dominant_colors(work_img, max_colors=5)
    mood_tags = _derive_mood_tags(brightness, warmth, saturation, contrast)
    suggested_description = _build_suggested_description(
        brightness=brightness,
        warmth=warmth,
        saturation=saturation,
        contrast=contrast,
        mood_tags=mood_tags,
        dominant_colors=dominant_colors,
        user_note=user_note,
    )

    return {
        "suggested_description": suggested_description,
        "mood_tags": mood_tags,
        "dominant_colors": dominant_colors,
        "brightness": brightness,
        "warmth": warmth,
        "saturation": saturation,
        "contrast": contrast,
        "width": int(width),
        "height": int(height),
        "format": img_format.lower(),
        "language": normalize_language(language),
        "analysis_source": "pillow_numpy_color_analysis",
    }
