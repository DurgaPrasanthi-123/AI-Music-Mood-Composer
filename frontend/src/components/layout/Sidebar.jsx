import { NavLink } from 'react-router-dom';
import { AudioWaveform, Clapperboard, Clock, Home, Library, Sparkles, X } from 'lucide-react';

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: Home, end: true },
  { to: '/composer', label: 'AI Composer', icon: Sparkles },
  { to: '/projects', label: 'Scene Projects', icon: Clapperboard },
  { to: '/library', label: 'Music Library', icon: Library },
  { to: '/history', label: 'History', icon: Clock },
];

export default function Sidebar({ open, onClose }) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-40 bg-navy-950/60 backdrop-blur-sm transition-opacity lg:hidden"
          aria-hidden="true"
          onClick={onClose}
        />
      )}
      <aside
        className={`ocean-sidebar fixed inset-y-0 left-0 z-50 flex w-64 shrink-0 flex-col p-4 shadow-2xl transition-all duration-200 ease-out lg:sticky lg:top-16 lg:z-20 lg:h-[calc(100vh-4rem)] lg:w-60 lg:translate-x-0 lg:shadow-none ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="mb-5 flex items-center justify-between border-b border-line-sidebar pb-4 lg:hidden">
          <div className="flex items-center gap-2.5">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-ocean-500 to-ocean-400 text-white shadow-ocean">
              <AudioWaveform className="h-4 w-4" />
            </span>
            <span className="text-sm font-bold text-white">MoodScore AI</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-ink-sidebar-muted transition hover:bg-surface-sidebar-hover hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mb-2.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-ink-sidebar-muted">
          Studio
        </p>

        <nav className="flex flex-1 flex-col gap-1.5" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-all duration-150 ${
                  isActive
                    ? 'bg-gradient-to-r from-ocean-500 to-ocean-600 text-white shadow-ocean'
                    : 'text-ink-sidebar/85 hover:bg-surface-sidebar-hover hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-6 rounded-2xl border border-line-sidebar bg-surface-sidebar-elevated/90 p-3.5 text-xs text-ink-sidebar-muted">
          <p className="font-semibold text-white">RAG-Grounded AI</p>
          <p className="mt-1 leading-relaxed">
            Powered by Groq Llama, Sentence Transformers (
            <code className="text-ocean-300">all-MiniLM-L6-v2</code>), and FAISS vector search.
          </p>
        </div>
      </aside>
    </>
  );
}
