import { Link, useNavigate } from 'react-router-dom';
import { AudioWaveform, LogOut, Menu, User } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import Badge from '../common/Badge';
import ThemeToggle from '../common/ThemeToggle';

export default function Navbar({ onMenuClick }) {
  const { user, health, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  return (
    <header className="sticky top-0 z-40 flex h-16 shrink-0 items-center justify-between border-b border-line-subtle bg-surface-navbar/90 px-4 backdrop-blur-lg transition-colors duration-200 sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuClick}
          aria-label="Toggle navigation menu"
          className="rounded-xl border border-transparent p-2 text-ink-secondary transition hover:border-line-subtle hover:bg-surface-card hover:text-ink-primary lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>
        <Link to="/" className="group flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-ocean-600 to-ocean-400 text-white shadow-ocean transition-transform duration-200 group-hover:scale-105">
            <AudioWaveform className="h-5 w-5" />
          </span>
          <div className="hidden sm:block">
            <p className="text-sm font-bold leading-none text-ink-primary">MoodScore AI</p>
            <p className="mt-0.5 text-[11px] text-ink-muted">Music Mood &amp; Scene Composer</p>
          </div>
        </Link>
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        {health && (
          <div className="hidden items-center gap-2 md:flex">
            <Badge tone={health.database_connected ? 'emerald' : 'amber'}>
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  health.database_connected ? 'bg-emerald-500 dark:bg-emerald-400' : 'bg-amber-500 dark:bg-amber-400'
                }`}
              />
              {health.database_connected ? 'DB Online' : 'DB Offline'}
            </Badge>
            <Badge tone="ocean">Audio: {health.audio_provider}</Badge>
          </div>
        )}

        <ThemeToggle />

        {user ? (
          <div className="flex items-center gap-2">
            <div className="hidden items-center gap-2 rounded-xl border border-line-subtle bg-surface-card px-3 py-1.5 text-xs text-ink-primary shadow-sm sm:flex">
              <User className="h-3.5 w-3.5 text-ocean-accent" />
              <span className="font-medium">{user.name}</span>
              {user.is_demo && <Badge tone="ocean">Demo</Badge>}
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="rounded-xl border border-line-subtle bg-surface-card p-2 text-ink-secondary shadow-sm transition hover:border-rose-300 hover:bg-rose-50 hover:text-rose-700 dark:hover:border-rose-500/40 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        ) : (
          <Link
            to="/auth"
            className="rounded-xl bg-gradient-to-r from-ocean-600 to-ocean-500 px-3.5 py-2 text-xs font-semibold text-white shadow-ocean transition hover:from-ocean-500 hover:to-ocean-400 active:scale-[0.98]"
          >
            Sign In
          </Link>
        )}
      </div>
    </header>
  );
}
