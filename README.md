# AI Music Mood and Scene Composer

An AI-powered music direction, prompt engineering, and background audio composition studio built with **React + Vite + Tailwind CSS**, **FastAPI**, **Groq Cloud API**, **HuggingFace Sentence Transformers (`all-MiniLM-L6-v2`) + FAISS RAG**, and **MongoDB Atlas**.

---

## Features

1. **Scene, Situation & Mood Input** — Describe any scene, story moment, mood, or creative brief.
2. **Emotion Detection** — Extracts primary/secondary emotions, sentiment, valence, arousal, and confidence.
3. **Genre & Instrument Recommendations** — Grounded in a curated music-theory and film-scoring RAG knowledge base.
4. **Tempo, Rhythm & Intensity** — Recommends BPM, tempo label, key signature, time signature, rhythm feel, and energy score (1–10).
5. **Detailed AI Music Prompts** — Generates concise, audio-API-ready prompts plus negative prompts you can copy, edit, or refine.
6. **Multiple Alternative Concepts** — Returns 3–4 distinct musical directions per scene so you can compare and pick the best fit.
7. **Scene-Wise Music Suggestions** — Create multi-scene projects (film, game, podcast, video) with mood arc visualization and continuity-aware suggestions.
8. **AI Audio Generation Integration** — Pluggable provider architecture supporting **Replicate (MusicGen / Stable Audio)**, **ElevenLabs Music**, **Stability AI**, and a built-in zero-cost **Mock WAV Synth** for local testing.
9. **Audio Playback & Preview** — Global persistent bottom audio player with HTTP `Range` seek/scrubbing, loop, volume, and mute.
10. **Save, Organize & Download** — Library with collections/folders, favorites, tags, search/filter, and one-click downloads.
11. **Prompt & Generation History** — Immutable timeline of analyses, concept regenerations, refinements, and generated tracks with one-click reopen.
12. **Composition Metadata** — Standardized technical + creative metadata with JSON and CSV export.

---

## Project Structure

```text
AI-Music-Mood-Composer/
├── frontend/     # React.js + Vite + Tailwind CSS (deployed on Vercel)
├── backend/      # Python + FastAPI + RAG + MongoDB Atlas (deployed on Render)
├── docs/         # Architecture notes & guides
├── .gitignore
└── README.md
```

---

## Quick Start (Local Development)

### 1. Backend Setup (`backend/`)

> **Python note:** For full `torch` + `sentence-transformers` + `faiss-cpu` prebuilt wheels, Python **3.11 or 3.12** is recommended (matching `backend/runtime.txt` used by Render).

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and fill in:
- `MONGODB_URI` (MongoDB Atlas connection string)
- `GROQ_API_KEY` (from https://console.groq.com)
- `JWT_SECRET` (any long random string)
- `AUDIO_PROVIDER=mock` (switch to `replicate`, `elevenlabs`, or `stability` + add matching API key for real AI music)

Build the FAISS vector index once:
```powershell
python scripts/build_faiss_index.py
```

Run the FastAPI server:
```powershell
uvicorn app.main:app --reload --port 8000
```

Interactive API docs: `http://localhost:8000/docs`

### 2. Frontend Setup (`frontend/`)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Variables

### Backend (`backend/.env` / Render)
| Variable | Required | Description |
|---|---|---|
| `MONGODB_URI` | Yes | MongoDB Atlas `mongodb+srv://...` URI |
| `MONGODB_DB_NAME` | No | Default: `ai_music_composer` |
| `GROQ_API_KEY` | Yes (for live LLM) | Groq Cloud API key |
| `GROQ_MODEL_PRIMARY` | No | Default: `openai/gpt-oss-120b` |
| `GROQ_MODEL_FAST` | No | Default: `openai/gpt-oss-20b` |
| `JWT_SECRET` | Yes | Secret used to sign auth & signed audio URL tokens |
| `DEMO_MODE_ENABLED` | No | Default: `true` (enables one-click Demo workspace) |
| `AUDIO_PROVIDER` | No | `mock` \| `replicate` \| `elevenlabs` \| `stability` |
| `REPLICATE_API_TOKEN` | If `AUDIO_PROVIDER=replicate` | Replicate API token |
| `ELEVENLABS_API_KEY` | If `AUDIO_PROVIDER=elevenlabs` | ElevenLabs API key |
| `STABILITY_API_KEY` | If `AUDIO_PROVIDER=stability` | Stability AI API key |
| `ALLOWED_ORIGINS` | Yes (prod) | Comma-separated frontend URLs |

### Frontend (`frontend/.env` / Vercel)
| Variable | Required | Description |
|---|---|---|
| `VITE_API_BASE_URL` | Yes | e.g., `http://localhost:8000/api/v1` or `https://your-api.onrender.com/api/v1` |

---

## Deployment

### Backend on Render
1. Push repository to GitHub (verify `.env` is ignored).
2. Create a new **Web Service** on Render pointing to `backend/` (or import `backend/render.yaml`).
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Health check path: `/api/v1/health`
6. Add all backend environment variables in Render Dashboard.
7. Whitelist Render outbound IPs in **MongoDB Atlas → Network Access**.

### Frontend on Vercel
1. Import repository in Vercel with **Root Directory** set to `frontend`.
2. Build command: `npm run build` | Output directory: `dist`.
3. Add `VITE_API_BASE_URL=https://your-render-service.onrender.com/api/v1`.
4. Deploy and copy your Vercel URL into Render's `ALLOWED_ORIGINS`.

---

## Running Backend Tests

```powershell
cd backend
pytest
```

## License
MIT
