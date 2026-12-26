import { Activity } from 'lucide-react';

export default function SceneMoodArc({ scenes }) {
  const scored = (scenes || []).filter((s) => s.mood_summary?.intensity_score != null);
  if (scored.length === 0) return null;

  return (
    <div className="studio-card p-5">
      <div className="mb-4 flex items-center gap-2">
        <Activity className="h-4 w-4 text-cyan-400" />
        <h3 className="text-sm font-semibold text-white">Scene-Wise Mood &amp; Energy Arc</h3>
      </div>

      <div className="flex h-36 items-end gap-3 overflow-x-auto pb-2">
        {scenes.map((scene) => {
          const score = scene.mood_summary?.intensity_score ?? 0;
          const heightPct = score > 0 ? Math.max(15, score * 10) : 8;
          return (
            <div key={scene.id} className="flex min-w-[96px] flex-1 flex-col items-center gap-1.5">
              <span className="text-[11px] font-semibold tabular-nums text-cyan-300">
                {score > 0 ? `${score}/10` : '—'}
              </span>
              <div className="flex h-24 w-full items-end justify-center rounded-lg bg-studio-950/70 p-1">
                <div
                  className={`w-full rounded-md transition-all ${
                    score > 0
                      ? 'bg-gradient-to-t from-indigo-500 via-violet-500 to-cyan-400'
                      : 'bg-studio-800'
                  }`}
                  style={{ height: `${heightPct}%` }}
                />
              </div>
              <p className="w-full truncate text-center text-[11px] font-medium text-slate-200">
                S{scene.order_index}: {scene.title}
              </p>
              <p className="truncate text-[10px] text-slate-400">
                {scene.mood_summary?.primary_emotion || 'Pending'}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
