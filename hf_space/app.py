"""Gradio ZeroGPU app template for hosting facebook/musicgen-small on Hugging Face Spaces.

This file is a LOCAL template for future deployment once your Hugging Face account is eligible
for ZeroGPU Spaces (verified email + account older than 30 days). It matches the exact contract
expected by `backend/app/providers/hf_space_provider.py`:

    client.predict(prompt, duration_sec, api_name="/generate") -> path to WAV file
"""

from __future__ import annotations

import os
import tempfile

import gradio as gr
import numpy as np
import scipy.io.wavfile as wavfile
import spaces
import torch
from transformers import AutoProcessor, MusicgenForConditionalGeneration

MODEL_ID = os.environ.get("MUSICGEN_MODEL_ID", "facebook/musicgen-small")
MIN_DURATION_SEC = 5
MAX_DURATION_SEC = int(os.environ.get("MUSICGEN_MAX_DURATION_SEC", "15"))

# Load weights once on CPU; ZeroGPU dynamically attaches CUDA inside @spaces.GPU calls.
processor = AutoProcessor.from_pretrained(MODEL_ID)
model = MusicgenForConditionalGeneration.from_pretrained(MODEL_ID)


def _normalize_to_int16(audio_array: np.ndarray) -> np.ndarray:
    """Convert float audio array to mono int16 PCM safely without clipping."""
    arr = np.asarray(audio_array, dtype=np.float32).squeeze()
    if arr.ndim > 1:
        arr = np.mean(arr, axis=0)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    if peak > 0.95:
        arr = arr * (0.95 / peak)
    return np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)


@spaces.GPU(duration=60)
def generate_music(prompt: str, duration_sec: int = 10) -> str:
    """Generate a WAV clip from an English music prompt using MusicGen on ZeroGPU."""
    clean_prompt = (prompt or "").strip()
    if not clean_prompt:
        raise gr.Error("Please provide a non-empty English music prompt.")

    clamped_duration = max(MIN_DURATION_SEC, min(MAX_DURATION_SEC, int(duration_sec)))
    # MusicGen generates ~50 audio tokens per second at 32 kHz
    max_new_tokens = int(clamped_duration * 50)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device)
    inputs = processor(text=[clean_prompt], padding=True, return_tensors="pt").to(device)

    with torch.inference_mode():
        audio_values = model.generate(**inputs, max_new_tokens=max_new_tokens)

    sampling_rate = int(model.config.audio_encoder.sampling_rate)
    pcm16 = _normalize_to_int16(audio_values[0].cpu().numpy())

    tmp_file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    try:
        wavfile.write(tmp_file.name, rate=sampling_rate, data=pcm16)
        return tmp_file.name
    finally:
        tmp_file.close()


demo = gr.Interface(
    fn=generate_music,
    inputs=[
        gr.Textbox(
            label="English Music Prompt",
            placeholder="Calm lo-fi Rhodes piano at 78 BPM in A minor, soft vinyl crackle...",
            lines=3,
        ),
        gr.Slider(
            minimum=MIN_DURATION_SEC,
            maximum=MAX_DURATION_SEC,
            step=1,
            value=10,
            label="Duration (seconds)",
        ),
    ],
    outputs=gr.Audio(type="filepath", label="Generated Music (WAV)"),
    title="MoodScore AI — MusicGen ZeroGPU Worker",
    description=(
        f"Generates short background audio clips using `{MODEL_ID}` on Hugging Face ZeroGPU. "
        "Exposes `api_name='/generate'` for backend integration."
    ),
    api_name="generate",
)

if __name__ == "__main__":
    demo.queue(max_size=5).launch()
