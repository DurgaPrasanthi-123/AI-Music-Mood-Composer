import { Activity } from 'lucide-react';

export default function SceneMoodArc({ scenes }) {
  const scored = (scenes || []).filter((s) => s.mood_summary?.intensity_score != null);
  if (scored.length === 0) return null;

  return (
    <div className="ocean-card p-5 sm:p-6">
      <div className="mb-4 flex items-center gap-2.5">
        <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
          <Activity className="h-4 w-4" />
        </span>
        <h3 className="text-base font-semibold text-ink-primary">
          Scene-Wise Mood &amp; Energy Arc
        </h3>
      </div>

      <div className="flex h-40 items-end gap-3 overflow-x-auto pb-2">
        {scenes.map((scene) => {
          const score = scene.mood_summary?.intensity_score ?? 0;
          const heightPct = score > 0 ? Math.max(15, score * 10) : 8;
          return (
            <div key={scene.id} className="flex min-w-[96px] flex-1 flex-col items-center gap-1.5">
              <span className="text-[11px] font-semibold tabular-nums text-ocean-accent">
                {score > 0 ? `${score}/10` : '—'}
              </span>
              <div className="flex h-24 w-full items-end justify-center rounded-xl border border-line-subtle bg-surface-card-alt p-1.5">
                <div
                  className={`w-full rounded-lg transition-all duration-500 ${
                    score > 0
                      ? 'bg-gradient-to-t from-ocean-600 via-ocean-500 to-sky-400 shadow-sm dark:from-ocean-500 dark:via-ocean-400 dark:to-sky-300'
                      : 'bg-ocean-100 dark:bg-navy-800'
                  }`}
                  style={{ height: `${heightPct}%` }}
                />
              </div>
              <p className="w-full truncate text-center text-[11px] font-semibold text-ink-primary">
                S{scene.order_index}: {scene.title}
              </p>
              <p className="truncate text-[10px] text-ink-muted">
                {scene.mood_summary?.primary_emotion || 'Pending'}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
