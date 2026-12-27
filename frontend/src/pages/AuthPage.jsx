import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AudioWaveform, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import Button from '../components/common/Button';
import ErrorBanner from '../components/common/ErrorBanner';

export default function AuthPage() {
  const { login, register, startDemo, health } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      if (mode === 'login') {
        await login({ email, password });
      } else {
        await register({ name, email, password });
      }
      navigate('/composer');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError('');
    setDemoBusy(true);
    try {
      await startDemo();
      navigate('/composer');
    } catch (err) {
      setError(err.message);
    } finally {
      setDemoBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-8 sm:py-10">
      <div className="ocean-card space-y-6 p-6 sm:p-8">
        <div className="flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-ocean-600 to-sky-400 text-white shadow-ocean">
            <AudioWaveform className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold tracking-tight text-ink-primary">
            {mode === 'login' ? 'Sign in to MoodScore AI' : 'Create Your Composer Account'}
          </h1>
          <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">
            Save generated music, organize collections, and keep your full prompt history private.
          </p>
        </div>

        <div className="grid grid-cols-2 gap-1 rounded-2xl border border-line-subtle bg-surface-card-alt p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`rounded-xl py-2 transition-all duration-200 ${
              mode === 'login'
                ? 'bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:from-ocean-500 dark:to-sky-500'
                : 'text-ink-secondary hover:text-ink-primary'
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`rounded-xl py-2 transition-all duration-200 ${
              mode === 'register'
                ? 'bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:from-ocean-500 dark:to-sky-500'
                : 'text-ink-secondary hover:text-ink-primary'
            }`}
          >
            Register
          </button>
        </div>

        <ErrorBanner message={error} onDismiss={() => setError('')} />

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="ocean-label" htmlFor="auth-name">
                Full Name
              </label>
              <input
                id="auth-name"
                className="ocean-input"
                placeholder="Alex Rivera"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}
          <div>
            <label className="ocean-label" htmlFor="auth-email">
              Email Address
            </label>
            <input
              id="auth-email"
              type="email"
              className="ocean-input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="ocean-label" htmlFor="auth-password">
              Password
            </label>
            <input
              id="auth-password"
              type="password"
              minLength={6}
              className="ocean-input"
              placeholder="Minimum 6 characters"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <Button type="submit" className="w-full" loading={busy}>
            {mode === 'login' ? 'Sign In' : 'Create Account'}
          </Button>
        </form>

        {(health?.demo_mode_enabled ?? true) && (
          <div className="border-t border-line-subtle pt-4 text-center">
            <Button variant="cyan" className="w-full" onClick={handleDemo} loading={demoBusy}>
              <Sparkles className="h-4 w-4" />
              Continue in Demo Workspace
            </Button>
            <p className="mt-2 text-[11px] text-ink-muted">
              Instant access to test mood analysis, RAG, and audio previews.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
