const TONES = {
  ocean:
    'bg-ocean-100 text-ocean-800 border-ocean-200 dark:bg-ocean-500/15 dark:text-ocean-200 dark:border-ocean-400/30',
  indigo:
    'bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-500/15 dark:text-indigo-200 dark:border-indigo-400/25',
  cyan:
    'bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-500/15 dark:text-sky-200 dark:border-sky-400/25',
  violet:
    'bg-blue-50 text-blue-800 border-blue-200 dark:bg-blue-500/15 dark:text-blue-200 dark:border-blue-400/25',
  emerald:
    'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-200 dark:border-emerald-400/25',
  amber:
    'bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-500/15 dark:text-amber-200 dark:border-amber-400/25',
  rose:
    'bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-500/15 dark:text-rose-200 dark:border-rose-400/25',
  slate:
    'bg-navy-50 text-ink-secondary border-line-subtle dark:bg-navy-800/80 dark:text-ink-secondary dark:border-navy-700',
};

export default function Badge({ children, tone = 'slate', className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors duration-200 ${TONES[tone] || TONES.slate} ${className}`}
    >
      {children}
    </span>
  );
}
