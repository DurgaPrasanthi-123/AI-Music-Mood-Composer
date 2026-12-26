const TONES = {
  indigo: 'bg-indigo-500/15 text-indigo-200 border-indigo-400/25',
  cyan: 'bg-cyan-500/15 text-cyan-200 border-cyan-400/25',
  violet: 'bg-violet-500/15 text-violet-200 border-violet-400/25',
  emerald: 'bg-emerald-500/15 text-emerald-200 border-emerald-400/25',
  amber: 'bg-amber-500/15 text-amber-200 border-amber-400/25',
  rose: 'bg-rose-500/15 text-rose-200 border-rose-400/25',
  slate: 'bg-studio-800 text-slate-300 border-studio-600/80',
};

export default function Badge({ children, tone = 'slate', className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONES[tone] || TONES.slate} ${className}`}
    >
      {children}
    </span>
  );
}
