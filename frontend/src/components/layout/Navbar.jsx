import { Link, useNavigate } from 'react-router-dom';
import { AudioWaveform, LogOut, Menu, User } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import Badge from '../common/Badge';

export default function Navbar({ onMenuClick }) {
  const { user, health, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  return (
    <header className="sticky top-0 z-40 flex h-16 shrink-0 items-center justify-between border-b border-studio-700/70 bg-studio-950/90 px-4 backdrop-blur-lg lg:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Toggle navigation menu"
          className="rounded-lg p-2 text-slate-300 hover:bg-studio-800 lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <Link to="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-cyan-400 text-white shadow-lg shadow-indigo-500/25">
            <AudioWaveform className="h-5 w-5" />
          </span>
          <div className="hidden sm:block">
            <p className="text-sm font-bold leading-none text-white">MoodScore AI</p>
            <p className="mt-0.5 text-[11px] text-slate-400">Music Mood &amp; Scene Composer</p>
          </div>
        </Link>
      </div>

      <div className="flex items-center gap-3">
        {health && (
          <div className="hidden items-center gap-2 md:flex">
            <Badge tone={health.database_connected ? 'emerald' : 'amber'}>
              <span
                className={`h-1.5 w-1.5 rounded-full ${health.database_connected ? 'bg-emerald-400' : 'bg-amber-400'}`}
              />
              {health.database_connected ? 'DB Online' : 'DB Offline'}
            </Badge>
            <Badge tone="cyan">Audio: {health.audio_provider}</Badge>
          </div>
        )}

        {user ? (
          <div className="flex items-center gap-2">
            <div className="hidden items-center gap-2 rounded-xl border border-studio-700 bg-studio-900 px-3 py-1.5 text-xs text-slate-200 sm:flex">
              <User className="h-3.5 w-3.5 text-indigo-300" />
              <span className="font-medium">{user.name}</span>
              {user.is_demo && <Badge tone="violet">Demo</Badge>}
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              className="rounded-xl border border-studio-700 bg-studio-900 p-2 text-slate-300 transition hover:border-rose-500/40 hover:text-rose-300"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <Link
            to="/auth"
            className="rounded-xl border border-indigo-400/30 bg-indigo-500/20 px-3.5 py-1.5 text-xs font-semibold text-indigo-200 transition hover:bg-indigo-500/30"
          >
            Sign In
          </Link>
        )}
      </div>
    </header>
  );
}
