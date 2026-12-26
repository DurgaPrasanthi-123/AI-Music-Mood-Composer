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
    <div className="mx-auto max-w-md py-8">
      <div className="studio-card space-y-6 p-7">
        <div className="flex flex-col items-center text-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-400 text-white shadow-lg shadow-indigo-500/25">
            <AudioWaveform className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-bold text-white">
            {mode === 'login' ? 'Sign in to MoodScore AI' : 'Create Your Composer Account'}
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Save generated music, organize collections, and keep your full prompt history private.
          </p>
        </div>

        <div className="grid grid-cols-2 rounded-xl border border-studio-700 bg-studio-950 p-1 text-xs font-medium">
          <button
            type="button"
            onClick={() => setMode('login')}
            className={`rounded-lg py-2 transition ${mode === 'login' ? 'bg-studio-800 text-white' : 'text-slate-400'}`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => setMode('register')}
            className={`rounded-lg py-2 transition ${mode === 'register' ? 'bg-studio-800 text-white' : 'text-slate-400'}`}
          >
            Register
          </button>
        </div>

        <ErrorBanner message={error} onDismiss={() => setError('')} />

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'register' && (
            <div>
              <label className="studio-label" htmlFor="auth-name">
                Full Name
              </label>
              <input
                id="auth-name"
                className="studio-input"
                placeholder="Alex Rivera"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
          )}
          <div>
            <label className="studio-label" htmlFor="auth-email">
              Email Address
            </label>
            <input
              id="auth-email"
              type="email"
              className="studio-input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="studio-label" htmlFor="auth-password">
              Password
            </label>
            <input
              id="auth-password"
              type="password"
              minLength={6}
              className="studio-input"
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
          <div className="border-t border-studio-700/70 pt-4 text-center">
            <Button variant="cyan" className="w-full" onClick={handleDemo} loading={demoBusy}>
              <Sparkles className="h-4 w-4" />
              Continue in Demo Workspace
            </Button>
            <p className="mt-2 text-[11px] text-slate-500">
              Instant access to test mood analysis, RAG, and audio previews.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
