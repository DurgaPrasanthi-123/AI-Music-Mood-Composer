import { useState } from 'react';
import { ArrowDown, ChevronDown, ChevronUp, GitMerge, Info } from 'lucide-react';
import Badge from '../common/Badge';

const TRANSITION_TONES = {
  crossfade: 'cyan',
  smooth_fade: 'indigo',
  tempo_ramp: 'amber',
  energy_shift: 'rose',
  harmonic_bridge: 'violet',
  silence_break: 'slate',
};

export default function SceneTransitionConnector({ transition }) {
  const [showSteps, setShowSteps] = useState(false);
  if (!transition) return null;

  const tone = TRANSITION_TONES[transition.transition_type] || 'indigo';
  const hasBpm = transition.bpm_from != null && transition.bpm_to != null;
  const hasEnergy = transition.energy_from != null && transition.energy_to != null;

  return (
    <div className="relative pl-6 sm:pl-8">
      {/* Vertical connector line */}
      <div className="pointer-events-none absolute inset-y-0 left-3 flex flex-col items-center sm:left-4">
        <div className="h-full w-px bg-gradient-to-b from-indigo-500/40 via-cyan-400/50 to-indigo-500/40" />
      </div>

      <div className="rounded-xl border border-dashed border-cyan-400/30 bg-studio-900/75 px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-cyan-400/30 bg-cyan-500/10 text-cyan-300">
              <GitMerge className="h-3.5 w-3.5" />
            </span>
            <span className="font-semibold text-slate-200">
              S{transition.from_order_index} <ArrowDown className="inline h-3 w-3 -rotate-90 text-slate-500" /> S{transition.to_order_index}
            </span>
            <Badge tone={tone}>{transition.transition_label}</Badge>
            <Badge tone="slate">~{transition.recommended_duration_sec}s</Badge>
          </div>

          {transition.mixing_steps?.length > 0 && (
            <button
              type="button"
              onClick={() => setShowSteps((v) => !v)}
              className="inline-flex items-center gap-1 text-[11px] font-medium text-cyan-300 hover:text-cyan-200"
            >
              {showSteps ? 'Hide steps' : 'Mixing steps'}
              {showSteps ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
            </button>
          )}
        </div>

        <p className="mt-2 leading-relaxed text-slate-300">{transition.description}</p>

        <div className="mt-2 flex flex-wrap gap-1.5">
          {transition.emotion_shift && <Badge tone="violet">{transition.emotion_shift}</Badge>}
          {hasBpm && (
            <Badge tone="cyan">
              {transition.bpm_from} → {transition.bpm_to} BPM
              {transition.bpm_delta ? ` (${transition.bpm_delta > 0 ? '+' : ''}${transition.bpm_delta})` : ''}
            </Badge>
          )}
          {hasEnergy && (
            <Badge tone="amber">
              Energy {transition.energy_from} → {transition.energy_to}/10
            </Badge>
          )}
          {transition.key_relationship && (
            <Badge tone="indigo">
              {transition.key_from} → {transition.key_to} ({transition.key_relationship})
            </Badge>
          )}
          {(transition.shared_instruments || []).length > 0 && (
            <Badge tone="emerald">Keep: {transition.shared_instruments.join(', ')}</Badge>
          )}
        </div>

        {showSteps && transition.mixing_steps?.length > 0 && (
          <ul className="mt-2.5 list-disc space-y-1 border-t border-studio-700/60 pl-5 pt-2 text-[11px] text-slate-300">
            {transition.mixing_steps.map((step, i) => (
              <li key={i}>{step}</li>
            ))}
          </ul>
        )}

        <p className="mt-2 flex items-center gap-1 text-[10px] text-slate-500">
          <Info className="h-3 w-3 shrink-0" />
          Transition guidance only — individual scene WAV files are not yet crossfaded together.
        </p>
      </div>
    </div>
  );
}
