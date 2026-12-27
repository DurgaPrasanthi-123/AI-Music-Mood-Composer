import { Moon, Sun } from 'lucide-react';
import { useTheme } from '../../context/ThemeContext';

export default function ThemeToggle({ className = '' }) {
  const { isDark, toggleTheme } = useTheme();
  const label = isDark ? 'Switch to light mode' : 'Switch to dark mode';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      aria-label={label}
      aria-pressed={isDark}
      title={label}
      className={`inline-flex items-center gap-2 rounded-xl border border-line-subtle bg-surface-card px-2.5 py-2 text-xs font-medium text-ink-secondary shadow-sm transition-all duration-200 hover:border-ocean-400/60 hover:bg-ocean-soft/60 hover:text-ocean-accent active:scale-95 sm:px-3 ${className}`}
    >
      {isDark ? (
        <Sun className="h-4 w-4 text-ocean-300 transition-transform duration-200" />
      ) : (
        <Moon className="h-4 w-4 text-ocean-600 transition-transform duration-200" />
      )}
      <span className="hidden sm:inline">{isDark ? 'Light' : 'Dark'}</span>
    </button>
  );
}
