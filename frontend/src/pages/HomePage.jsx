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
    <div className="space-y-8 sm:space-y-10">
      {/* Hero */}
      <section className="ocean-card relative overflow-hidden p-7 sm:p-12">
        <div className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-ocean-400/20 blur-3xl dark:bg-ocean-500/20" />
        <div className="pointer-events-none absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-sky-400/15 blur-3xl dark:bg-sky-500/15" />

        <div className="relative max-w-2xl space-y-5">
          <Badge tone="ocean">Groq Llama + Sentence Transformers + FAISS RAG</Badge>
          <h1 className="text-3xl font-extrabold tracking-tight text-ink-primary sm:text-5xl">
            Turn Any Scene or Mood into a{' '}
            <span className="bg-gradient-to-r from-ocean-600 via-ocean-500 to-sky-400 bg-clip-text text-transparent dark:from-ocean-300 dark:via-sky-300 dark:to-ocean-400">
              Cohesive Musical Score
            </span>
          </h1>
          <p className="text-base leading-relaxed text-ink-secondary">
            Describe a story beat, atmosphere, or emotion. Get instant emotion analysis, genre &amp;
            instrument blueprints, BPM/key guidance, tailored AI music prompts, and actual
            generated background audio.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to={user ? '/composer' : '/auth'}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-ocean-600 to-ocean-500 px-6 py-3 text-sm font-semibold text-white shadow-ocean transition hover:from-ocean-500 hover:to-ocean-400 active:scale-[0.98] dark:from-ocean-500 dark:to-sky-500"
            >
              <Sparkles className="h-4 w-4" />
              {user ? 'Open AI Composer' : 'Launch Studio'}
            </Link>
            <Link
              to="/projects"
              className="inline-flex items-center gap-2 rounded-xl border border-line bg-surface-card px-5 py-3 text-sm font-medium text-ink-primary shadow-sm transition hover:border-ocean-400/60 hover:bg-surface-card-alt hover:text-ocean-accent"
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
          <div key={title} className="ocean-card-hover space-y-2.5 p-5 sm:p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
              <Icon className="h-5 w-5" />
            </div>
            <h3 className="text-sm font-semibold text-ink-primary">{title}</h3>
            <p className="text-xs leading-relaxed text-ink-secondary">{desc}</p>
          </div>
        ))}
      </section>

      {/* Quick Actions */}
      <section className="ocean-card flex flex-wrap items-center justify-between gap-4 p-6">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-ink-primary">Pick Up Where You Left Off</h2>
          <p className="text-xs text-ink-secondary">
            Jump directly into your saved tracks or revisit past prompt iterations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/library"
            className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface-card px-4 py-2 text-xs font-medium text-ink-primary shadow-sm transition hover:border-ocean-400/60 hover:bg-surface-card-alt hover:text-ocean-accent"
          >
            <Library className="h-3.5 w-3.5" /> Music Library
          </Link>
          <Link
            to="/history"
            className="inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface-card px-4 py-2 text-xs font-medium text-ink-primary shadow-sm transition hover:border-ocean-400/60 hover:bg-surface-card-alt hover:text-ocean-accent"
          >
            <Clock className="h-3.5 w-3.5" /> View History
          </Link>
        </div>
      </section>
    </div>
  );
}
