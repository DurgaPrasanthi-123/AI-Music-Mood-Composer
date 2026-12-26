import { Link } from 'react-router-dom';
import {
  AudioWaveform,
  Clapperboard,
  Clock,
  FileJson,
  Library,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Badge from '../components/common/Badge';

const FEATURES = [
  {
    icon: Sparkles,
    title: 'Emotion & Mood Analysis',
    desc: 'Extract primary & secondary emotions, sentiment, valence, and arousal from any scene description.',
  },
  {
    icon: Wand2,
    title: 'RAG-Grounded Recommendations',
    desc: 'Uses all-MiniLM-L6-v2 embeddings + FAISS search over curated music-theory and film-scoring blueprints.',
  },
  {
    icon: AudioWaveform,
    title: 'Alternative Concepts & Audio',
    desc: 'Compare 3–4 distinct musical directions, refine prompts naturally, and generate playable audio tracks.',
  },
  {
    icon: Clapperboard,
    title: 'Scene-Wise Continuity',
    desc: 'Build multi-scene storyboards for films, games, or podcasts with harmonic/BPM mood arc tracking.',
  },
  {
    icon: Library,
    title: 'Library & Collections',
    desc: 'Save, favorite, tag, filter, organize into folders, preview with seekable playback, and download.',
  },
  {
    icon: FileJson,
    title: 'History & Metadata Export',
    desc: 'Track every prompt & generation snapshot and export clean composition metadata as JSON or CSV.',
  },
];

export default function HomePage() {
  const { user } = useAuth();

  return (
    <div className="space-y-10">
      {/* Hero */}
      <section className="studio-card relative overflow-hidden p-8 sm:p-12">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-cyan-500/15 blur-3xl" />

        <div className="relative max-w-2xl space-y-5">
          <Badge tone="indigo">Groq Llama + Sentence Transformers + FAISS RAG</Badge>
          <h1 className="text-3xl font-extrabold tracking-tight text-white sm:text-5xl">
            Turn Any Scene or Mood into a{' '}
            <span className="bg-gradient-to-r from-indigo-400 via-violet-400 to-cyan-300 bg-clip-text text-transparent">
              Cohesive Musical Score
            </span>
          </h1>
          <p className="text-base leading-relaxed text-slate-300">
            Describe a story beat, atmosphere, or emotion. Get instant emotion analysis, genre &amp;
            instrument blueprints, BPM/key guidance, tailored AI music prompts, and actual
            generated background audio.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to={user ? '/composer' : '/auth'}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-500 to-violet-500 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-indigo-500/25 transition hover:from-indigo-400 hover:to-violet-400"
            >
              <Sparkles className="h-4 w-4" />
              {user ? 'Open AI Composer' : 'Launch Studio'}
            </Link>
            <Link
              to="/projects"
              className="inline-flex items-center gap-2 rounded-xl border border-studio-600 bg-studio-800/80 px-5 py-3 text-sm font-medium text-slate-100 transition hover:bg-studio-700"
            >
              <Clapperboard className="h-4 w-4" />
              Scene Projects
            </Link>
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {FEATURES.map(({ icon: Icon, title, desc }) => (
          <div key={title} className="studio-card space-y-2.5 p-5 transition hover:border-studio-600">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-indigo-400/20 bg-indigo-500/10 text-indigo-300">
              <Icon className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-semibold text-white">{title}</h3>
            <p className="text-xs leading-relaxed text-slate-400">{desc}</p>
          </div>
        ))}
      </section>

      {/* Quick Actions */}
      <section className="studio-card flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-white">Pick Up Where You Left Off</h2>
          <p className="text-xs text-slate-400">
            Jump directly into your saved tracks or revisit past prompt iterations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/library"
            className="inline-flex items-center gap-1.5 rounded-xl border border-studio-600 bg-studio-800 px-4 py-2 text-xs font-medium text-slate-200 hover:bg-studio-700"
          >
            <Library className="h-3.5 w-3.5" /> Music Library
          </Link>
          <Link
            to="/history"
            className="inline-flex items-center gap-1.5 rounded-xl border border-studio-600 bg-studio-800 px-4 py-2 text-xs font-medium text-slate-200 hover:bg-studio-700"
          >
            <Clock className="h-3.5 w-3.5" /> View History
          </Link>
        </div>
      </section>
    </div>
  );
}
