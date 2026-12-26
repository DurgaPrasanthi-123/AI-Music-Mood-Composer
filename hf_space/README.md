---
title: MoodScore AI MusicGen Worker
emoji: 🎵
colorFrom: indigo
colorTo: cyan
sdk: gradio
sdk_version: 5.0.0
app_file: app.py
pinned: false
---

# MoodScore AI — Hugging Face ZeroGPU MusicGen Template

Local template only — **no Hugging Face Space has been created yet**.

## When to Deploy
Once your Hugging Face account meets ZeroGPU eligibility (verified email and account age > 30 days):

1. Create a new **private** Space on Hugging Face using **Gradio SDK** and **ZeroGPU** hardware (free, no payment details required).
2. Upload `app.py`, `requirements.txt`, and this `README.md`.
3. Wait for the Space to finish building.
4. Create a **read-only fine-grained** Hugging Face token (`HF_TOKEN`) so your private backend can call the Space.
5. In your backend virtual environment (`backend\.venv`):
   ```powershell
   pip install gradio_client
   ```
6. Update `backend/.env` (never expose `HF_TOKEN` to the React frontend or commit it to Git):
   ```env
   AUDIO_PROVIDER=hf_space_musicgen
   HF_SPACE_ID=your-username/your-space-name
   HF_TOKEN=your_read_only_hf_token
   HF_SPACE_MAX_DURATION_SEC=15
   HF_SPACE_TIMEOUT_SECONDS=120
   HF_SPACE_FALLBACK_TO_MOCK=true
   ```
7. Restart FastAPI (`uvicorn app.main:app --reload --port 8000`).

## Notes
- Daily free ZeroGPU quotas are limited; keep `HF_SPACE_FALLBACK_TO_MOCK=true` so the app falls back cleanly to `MockAudioProvider` (explicitly labeled `provider: "mock"`) if quota is exceeded.
- Keep `AUDIO_PROVIDER=mock` while developing locally without a live Space.
