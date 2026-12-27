import { HeartPulse } from 'lucide-react';
import Badge from '../common/Badge';

function MeterRow({ label, value, colorClass }) {
  const pct = Math.round(Math.max(0, Math.min(1, value ?? 0.5)) * 100);
  return (
    <div className="space-y-1.5 rounded-xl border border-line-subtle bg-surface-card-alt/70 p-3">
      <div className="flex justify-between text-xs">
        <span className="font-medium text-ink-secondary">{label}</span>
        <span className="font-bold tabular-nums text-ink-primary">{pct}%</span>
      </div>
      <div className="h-2.5 overflow-hidden rounded-full bg-ocean-100 dark:bg-navy-800">
        <div
          className={`h-full rounded-full transition-all duration-500 ${colorClass}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

export default function EmotionBreakdown({ emotions, ragRefs = [] }) {
  if (!emotions) return null;

  return (
    <div className="ocean-card space-y-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
            <HeartPulse className="h-4 w-4" />
          </span>
          <h3 className="text-base font-semibold text-ink-primary">Detected Emotion Profile</h3>
        </div>
        <Badge tone="cyan">Sentiment: {emotions.sentiment}</Badge>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="ocean" className="px-3.5 py-1 text-sm font-semibold">
          Primary: {emotions.primary}
        </Badge>
        {(emotions.secondary || []).map((sec) => (
          <Badge key={sec} tone="slate">
            {sec}
          </Badge>
        ))}
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <MeterRow
          label="Valence (Positivity)"
          value={emotions.valence}
          colorClass="bg-gradient-to-r from-ocean-600 to-sky-400"
        />
        <MeterRow
          label="Arousal (Energy)"
          value={emotions.arousal}
          colorClass="bg-gradient-to-r from-amber-400 to-rose-500"
        />
        <MeterRow
          label="Confidence"
          value={emotions.confidence}
          colorClass="bg-gradient-to-r from-emerald-500 to-teal-400"
        />
      </div>

      {ragRefs.length > 0 && (
        <div className="border-t border-line-subtle pt-3.5">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            RAG Knowledge Base Matches
          </p>
          <div className="flex flex-wrap gap-1.5">
            {ragRefs.map((ref) => (
              <span
                key={ref.kb_id}
                title={`Category: ${ref.category}`}
                className="rounded-lg border border-ocean-200 bg-ocean-soft/60 px-2.5 py-1 text-[11px] font-medium text-ocean-800 dark:border-ocean-400/25 dark:bg-ocean-500/10 dark:text-ocean-200"
              >
                {ref.title} ({Math.round(ref.score * 100)}%)
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
