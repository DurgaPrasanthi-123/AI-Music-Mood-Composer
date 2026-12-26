import { Activity, Disc3, Gauge, Guitar, Music, Waves } from 'lucide-react';
import Badge from '../common/Badge';

export default function MusicalParamsPanel({ concept }) {
  if (!concept) return null;
  const mp = concept.musical_params || {};

  return (
    <div className="studio-card space-y-4 p-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Disc3 className="h-4 w-4 text-cyan-400" />
          <h3 className="text-sm font-semibold text-white">Musical Blueprint — {concept.title}</h3>
        </div>
        <Badge tone="indigo">{concept.style_label}</Badge>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
            <Gauge className="h-3.5 w-3.5 text-cyan-400" /> Tempo
          </p>
          <p className="mt-1 text-xl font-bold tabular-nums text-white">{mp.tempo_bpm} BPM</p>
          <p className="text-xs text-slate-400">{mp.tempo_label}</p>
        </div>

        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
            <Activity className="h-3.5 w-3.5 text-amber-400" /> Intensity
          </p>
          <p className="mt-1 text-xl font-bold text-white">{mp.intensity}</p>
          <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-studio-800">
            <div
              className="h-full rounded-full bg-gradient-to-r from-emerald-400 via-amber-400 to-rose-500"
              style={{ width: `${(mp.intensity_score || 5) * 10}%` }}
            />
          </div>
        </div>

        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
            <Music className="h-3.5 w-3.5 text-violet-400" /> Key &amp; Meter
          </p>
          <p className="mt-1 text-xl font-bold text-white">{mp.key_signature}</p>
          <p className="text-xs text-slate-400">Time Signature: {mp.time_signature}</p>
        </div>

        <div className="rounded-xl border border-studio-700/70 bg-studio-950/70 p-3">
          <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-slate-400">
            <Waves className="h-3.5 w-3.5 text-indigo-400" /> Rhythm Feel
          </p>
          <p className="mt-1 text-xs leading-relaxed text-slate-200">{mp.rhythm}</p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            Recommended Genres
          </p>
          <div className="flex flex-wrap gap-1.5">
            {(concept.genres || []).map((genre) => (
              <Badge key={genre} tone="violet">
                {genre}
              </Badge>
            ))}
          </div>
        </div>
        <div>
          <p className="mb-1.5 flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <Guitar className="h-3.5 w-3.5" /> Recommended Instruments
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
