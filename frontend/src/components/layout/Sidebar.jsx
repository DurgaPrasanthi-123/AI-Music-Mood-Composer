import { NavLink } from 'react-router-dom';
import { Clapperboard, Clock, Home, Library, Sparkles, X } from 'lucide-react';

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
          className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={onClose}
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-60 shrink-0 flex-col border-r border-studio-700/70 bg-studio-950/95 p-4 transition-transform lg:sticky lg:top-16 lg:z-20 lg:h-[calc(100vh-4rem)] lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="mb-4 flex items-center justify-between lg:hidden">
          <span className="text-sm font-semibold text-white">Navigation</span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-studio-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex flex-1 flex-col gap-1.5" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={onClose}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  isActive
                    ? 'border border-indigo-400/25 bg-gradient-to-r from-indigo-500/20 to-violet-500/10 text-white shadow-sm'
                    : 'border border-transparent text-slate-400 hover:bg-studio-900 hover:text-slate-100'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="mt-6 rounded-xl border border-studio-700/70 bg-studio-900/70 p-3.5 text-xs text-slate-400">
          <p className="font-semibold text-slate-200">RAG-Grounded AI</p>
          <p className="mt-1 leading-relaxed">
            Powered by Groq Llama, Sentence Transformers (<code className="text-cyan-300">all-MiniLM-L6-v2</code>),
            and FAISS vector search.
          </p>
        </div>
      </aside>
    </>
  );
}
