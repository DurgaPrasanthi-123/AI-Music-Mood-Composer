import { Activity, Check, Gauge, Music2 } from 'lucide-react';
import Badge from '../common/Badge';

export default function ConceptCard({ concept, active, onSelect }) {
  const mp = concept.musical_params || {};

  return (
    <button
      type="button"
      onClick={() => onSelect(concept.concept_id)}
      aria-pressed={active}
      className={`group flex h-full flex-col rounded-2xl border p-5 text-left transition-all duration-200 ${
        active
          ? 'border-ocean-500 bg-ocean-soft/45 shadow-ocean ring-2 ring-ocean-500/20 dark:border-ocean-400 dark:bg-ocean-500/15 dark:ring-ocean-400/25'
          : 'border-line-subtle bg-surface-card shadow-card hover:-translate-y-0.5 hover:border-ocean-400/60 hover:shadow-ocean dark:bg-surface-card/90 dark:shadow-card-dark'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <Badge tone={active ? 'ocean' : 'cyan'}>{concept.style_label}</Badge>
        {active && (
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-gradient-to-br from-ocean-600 to-ocean-400 text-white shadow-sm">
            <Check className="h-3.5 w-3.5" />
          </span>
        )}
      </div>

      <h4 className="mt-3 text-base font-semibold text-ink-primary">{concept.title}</h4>
      <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-ink-secondary">
        {concept.rationale}
      </p>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {(concept.genres || []).map((g) => (
          <span
            key={g}
            className="rounded-lg border border-line-subtle bg-surface-card-alt px-2.5 py-0.5 text-[11px] font-medium text-ink-secondary"
          >
            {g}
          </span>
        ))}
      </div>

      <div className="mt-auto grid grid-cols-3 gap-2 border-t border-line-subtle pt-3.5 text-[11px] font-medium text-ink-secondary">
        <div className="flex items-center gap-1">
          <Gauge className="h-3.5 w-3.5 shrink-0 text-ocean-accent" />
          <span className="tabular-nums">{mp.tempo_bpm} BPM</span>
        </div>
        <div className="flex items-center gap-1">
          <Activity className="h-3.5 w-3.5 shrink-0 text-amber-500 dark:text-amber-400" />
          <span>{mp.intensity_score}/10</span>
        </div>
        <div className="flex items-center gap-1 truncate">
          <Music2 className="h-3.5 w-3.5 shrink-0 text-sky-600 dark:text-sky-400" />
          <span className="truncate">{mp.key_signature}</span>
        </div>
      </div>
    </button>
  );
}
