import { Link } from 'react-router-dom';
import { Home } from 'lucide-react';

export default function NotFoundPage() {
  return (
    <div className="ocean-card mx-auto my-8 max-w-md space-y-4 p-10 text-center">
      <p className="text-5xl font-extrabold text-ocean-accent">404</p>
      <h1 className="text-lg font-semibold text-ink-primary">Page Not Found</h1>
      <p className="text-sm text-ink-secondary">The studio page you requested doesn’t exist.</p>
      <Link
        to="/"
        className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-ocean-600 to-ocean-500 px-5 py-2.5 text-sm font-semibold text-white shadow-ocean transition hover:from-ocean-500 hover:to-ocean-400 active:scale-[0.98]"
      >
        <Home className="h-4 w-4" /> Back Home
      </Link>
    </div>
  );
}
