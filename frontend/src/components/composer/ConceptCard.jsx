import { Activity, Check, Gauge, Music2 } from 'lucide-react';
import Badge from '../common/Badge';

export default function ConceptCard({ concept, active, onSelect }) {
  const mp = concept.musical_params || {};

  return (
    <button
      type="button"
      onClick={() => onSelect(concept.concept_id)}
      className={`group flex h-full flex-col rounded-2xl border p-4 text-left transition ${
        active
          ? 'border-indigo-400 bg-indigo-500/10 shadow-lg shadow-indigo-500/15 ring-1 ring-indigo-400/40'
          : 'border-studio-700/80 bg-studio-900/70 hover:border-studio-600 hover:bg-studio-850'
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <Badge tone={active ? 'indigo' : 'cyan'}>{concept.style_label}</Badge>
        {active && (
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-500 text-white">
            <Check className="h-3 w-3" />
          </span>
        )}
      </div>

      <h4 className="mt-3 text-base font-semibold text-white">{concept.title}</h4>
      <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-400">{concept.rationale}</p>

      <div className="mt-3 flex flex-wrap gap-1.5">
        {(concept.genres || []).map((g) => (
          <span key={g} className="rounded-md bg-studio-800 px-2 py-0.5 text-[11px] text-slate-300">
            {g}
          </span>
        ))}
      </div>

      <div className="mt-auto grid grid-cols-3 gap-2 border-t border-studio-700/60 pt-3 text-[11px] text-slate-300">
        <div className="flex items-center gap-1">
          <Gauge className="h-3.5 w-3.5 text-cyan-400" />
          <span className="tabular-nums">{mp.tempo_bpm} BPM</span>
        </div>
        <div className="flex items-center gap-1">
          <Activity className="h-3.5 w-3.5 text-amber-400" />
          <span>{mp.intensity_score}/10</span>
        </div>
        <div className="flex items-center gap-1 truncate">
          <Music2 className="h-3.5 w-3.5 shrink-0 text-violet-400" />
          <span className="truncate">{mp.key_signature}</span>
        </div>
      </div>
    </button>
  );
}
