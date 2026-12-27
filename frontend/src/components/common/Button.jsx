import { Loader2 } from 'lucide-react';

const VARIANTS = {
  primary:
    'bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean hover:from-ocean-500 hover:to-ocean-400 border border-ocean-500/40 dark:from-ocean-500 dark:to-sky-500 dark:hover:from-ocean-400 dark:hover:to-sky-400 dark:border-ocean-300/30',
  secondary:
    'bg-surface-card text-ink-primary hover:bg-surface-card-alt hover:border-ocean-400/60 border border-line shadow-sm',
  ghost:
    'bg-transparent text-ink-secondary hover:bg-ocean-soft/60 hover:text-ink-primary border border-transparent',
  danger:
    'bg-rose-50 text-rose-700 hover:bg-rose-100 border border-rose-200 dark:bg-rose-500/15 dark:text-rose-200 dark:hover:bg-rose-500/25 dark:border-rose-500/35',
  cyan:
    'bg-ocean-soft text-ocean-800 hover:bg-ocean-200/80 border border-ocean-200 dark:bg-ocean-500/15 dark:text-ocean-200 dark:hover:bg-ocean-500/25 dark:border-ocean-400/35',
};

const SIZES = {
  sm: 'px-3 py-1.5 text-xs gap-1.5 rounded-lg',
  md: 'px-4 py-2.5 text-sm gap-2 rounded-xl',
  lg: 'px-5 py-3 text-sm font-semibold gap-2 rounded-xl',
};

export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled = false,
  className = '',
  type = 'button',
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center font-medium transition-all duration-200 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTS[variant] || VARIANTS.primary} ${SIZES[size] || SIZES.md} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" />}
      {children}
    </button>
  );
}
