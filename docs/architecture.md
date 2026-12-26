# Architecture & Reference Guide

This repository implements **AI Music Mood and Scene Composer** with separate `frontend/` and `backend/` applications communicating over a versioned REST JSON API (`/api/v1`).

## High-Level Flow

1. **React + Vite + Tailwind CSS (`frontend/`, deployed on Vercel)** sends user scene/mood descriptions and controls to FastAPI.
2. **FastAPI (`backend/`, deployed on Render)** validates requests via Pydantic v2 schemas and enforces JWT ownership checks.
3. **RAG Pipeline (`backend/app/rag/`)** embeds the user's scene description with HuggingFace `all-MiniLM-L6-v2` and retrieves balanced music-theory, mood, genre, and soundtrack records from a cosine-similarity FAISS index (`IndexFlatIP`).
   - Run `python scripts/build_faiss_index.py` inside `backend/` after updating `backend/data/knowledge_base/*.json`.
   - If heavy ML libraries (`torch`/`faiss-cpu`) are unavailable in a lightweight dev environment, the retriever automatically falls back to lexical cosine + tag overlap so endpoints continue working gracefully.
4. **Groq Cloud LLM (`backend/app/ai/`)** synthesizes structured JSON containing emotions (valence/arousal/confidence), 2–4 distinct alternative music concepts, BPM/key/rhythm/intensity guidance, AI-audio-ready prompts, negative prompts, and composition metadata.
5. **Pluggable Audio Providers (`backend/app/providers/`)** run asynchronously via FastAPI background tasks with frontend status polling (`2.2s` interval):
   - `mock` (default, zero-cost ambient chord WAV preview matched to BPM & key)
   - `replicate` (Meta MusicGen / Stable Audio via Replicate REST API)
   - `elevenlabs` (ElevenLabs Music API)
   - `stability` (Stability AI Stable Audio API)
6. **MongoDB Atlas (`backend/app/core/database.py`)** persists users, projects, scenes, compositions, generation jobs, tracks, collections, history logs, and GridFS audio files using PyMongo's native `AsyncMongoClient`.

## Security Checklist

- Never commit `.env` files — only `.env.example` templates are tracked.
- Only `VITE_API_BASE_URL` is exposed to the frontend bundle.
- Audio `<audio src="...">` streaming and download routes use short-lived track-scoped signed JWT query tokens.
- CORS uses an explicit `ALLOWED_ORIGINS` allowlist.
- All database queries scope records by the authenticated `user_id`.
