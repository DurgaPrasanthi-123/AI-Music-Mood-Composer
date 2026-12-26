import { Link } from 'react-router-dom';
import { Home } from 'lucide-react';

export default function NotFoundPage() {
  return (
    <div className="studio-card mx-auto max-w-md space-y-4 p-10 text-center">
      <p className="text-5xl font-extrabold text-indigo-400">404</p>
      <h1 className="text-lg font-semibold text-white">Page Not Found</h1>
      <p className="text-sm text-slate-400">The studio page you requested doesn’t exist.</p>
      <Link
        to="/"
        className="inline-flex items-center gap-2 rounded-xl bg-indigo-500 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-400"
      >
        <Home className="h-4 w-4" /> Back Home
      </Link>
    </div>
  );
}
