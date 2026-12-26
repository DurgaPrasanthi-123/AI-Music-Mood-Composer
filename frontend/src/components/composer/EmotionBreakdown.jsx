import { HeartPulse } from 'lucide-react';
import Badge from '../common/Badge';

function MeterRow({ label, value, colorClass }) {
  const pct = Math.round(Math.max(0, Math.min(1, value ?? 0.5)) * 100);
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="font-semibold tabular-nums text-slate-200">{pct}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-studio-800">
        <div className={`h-full rounded-full transition-all ${colorClass}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function EmotionBreakdown({ emotions, ragRefs = [] }) {
  if (!emotions) return null;

  return (
    <div className="studio-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <HeartPulse className="h-4 w-4 text-rose-400" />
          <h3 className="text-sm font-semibold text-white">Detected Emotion Profile</h3>
        </div>
        <Badge tone="violet">Sentiment: {emotions.sentiment}</Badge>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="indigo" className="px-3 py-1 text-sm font-semibold">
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
          colorClass="bg-gradient-to-r from-indigo-500 to-cyan-400"
        />
        <MeterRow
          label="Arousal (Energy)"
          value={emotions.arousal}
          colorClass="bg-gradient-to-r from-amber-400 to-rose-500"
        />
        <MeterRow
          label="Confidence"
          value={emotions.confidence}
          colorClass="bg-gradient-to-r from-emerald-500 to-teal-300"
        />
      </div>

      {ragRefs.length > 0 && (
        <div className="border-t border-studio-700/70 pt-3">
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            RAG Knowledge Base Matches
          </p>
          <div className="flex flex-wrap gap-1.5">
            {ragRefs.map((ref) => (
              <span
                key={ref.kb_id}
                title={`Category: ${ref.category}`}
                className="rounded-md border border-cyan-400/20 bg-cyan-500/10 px-2 py-0.5 text-[11px] text-cyan-200"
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
