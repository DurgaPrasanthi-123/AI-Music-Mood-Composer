import { Activity, Disc3, Gauge, Guitar, Music, Waves } from 'lucide-react';
import Badge from '../common/Badge';

export default function MusicalParamsPanel({ concept }) {
  if (!concept) return null;
  const mp = concept.musical_params || {};

  return (
    <div className="ocean-card space-y-5 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
            <Disc3 className="h-4 w-4" />
          </span>
          <h3 className="text-base font-semibold text-ink-primary">
            Musical Blueprint — {concept.title}
          </h3>
        </div>
        <Badge tone="ocean">{concept.style_label}</Badge>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            <Gauge className="h-3.5 w-3.5 text-ocean-accent" /> Tempo
          </p>
          <p className="mt-1.5 text-xl font-bold tabular-nums text-ink-primary">
            {mp.tempo_bpm} BPM
          </p>
          <p className="text-xs text-ink-secondary">{mp.tempo_label}</p>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            <Activity className="h-3.5 w-3.5 text-amber-500 dark:text-amber-400" /> Intensity
          </p>
          <p className="mt-1.5 text-xl font-bold text-ink-primary">{mp.intensity}</p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-ocean-100 dark:bg-navy-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-emerald-500 via-amber-400 to-rose-500 transition-all duration-500"
              style={{ width: `${(mp.intensity_score || 5) * 10}%` }}
            />
          </div>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            <Music className="h-3.5 w-3.5 text-sky-600 dark:text-sky-400" /> Key &amp; Meter
          </p>
          <p className="mt-1.5 text-xl font-bold text-ink-primary">{mp.key_signature}</p>
          <p className="text-xs text-ink-secondary">Time Signature: {mp.time_signature}</p>
        </div>

        <div className="rounded-2xl border border-line-subtle bg-surface-card-alt/80 p-3.5">
          <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            <Waves className="h-3.5 w-3.5 text-ocean-accent" /> Rhythm Feel
          </p>
          <p className="mt-1.5 text-xs leading-relaxed text-ink-primary">{mp.rhythm}</p>
        </div>
      </div>

      <div className="grid gap-4 border-t border-line-subtle pt-4 sm:grid-cols-2">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-ink-muted">
            Recommended Genres
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(concept.genres || []).map((genre) => (
              <Badge key={genre} tone="ocean">
                {genre}
              </Badge>
            ))}
          </div>
        </div>
        <div>
          <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-muted">
            <Guitar className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" /> Recommended Instruments
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(concept.instruments || []).map((inst) => (
              <Badge key={inst} tone="emerald">
                {inst}
              </Badge>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
