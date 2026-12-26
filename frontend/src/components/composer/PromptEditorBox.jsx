import { useEffect, useState } from 'react';
import { Check, Copy, Play, Wand2 } from 'lucide-react';
import Button from '../common/Button';

const DURATION_OPTIONS = [10, 15, 20, 30, 45, 60];

function normalizeDurationOption(val) {
  const num = Number(val);
  if (!Number.isFinite(num) || num <= 0) return 30;
  return DURATION_OPTIONS.reduce((closest, opt) =>
    Math.abs(opt - num) < Math.abs(closest - num) ? opt : closest
  );
}

export default function PromptEditorBox({
  concept,
  compositionId,
  defaultDurationSec = 30,
  audioProvider = 'mock',
  onRefine,
  refining,
  onGenerateAudio,
  generating,
  job,
}) {
  const [promptDraft, setPromptDraft] = useState(concept?.audio_prompt || '');
  const [feedback, setFeedback] = useState('');
  const [durationSec, setDurationSec] = useState(() => normalizeDurationOption(defaultDurationSec));
  const [trackTitle, setTrackTitle] = useState(concept?.title || '');
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setPromptDraft(concept?.audio_prompt || '');
    setTrackTitle(concept?.title || '');
  }, [concept?.concept_id, concept?.audio_prompt, concept?.title]);

  useEffect(() => {
    setDurationSec(normalizeDurationOption(defaultDurationSec));
  }, [compositionId, defaultDurationSec]);

  if (!concept) return null;

  const handleCopy = async () => {
    await navigator.clipboard.writeText(promptDraft);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const handleRefine = async () => {
    if (!feedback.trim()) return;
    await onRefine(concept.concept_id, feedback.trim());
    setFeedback('');
  };

  return (
    <div className="studio-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-white">AI Music Generation Prompt</h3>
        <Button variant="secondary" size="sm" onClick={handleCopy}>
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? 'Copied!' : 'Copy Prompt'}
        </Button>
      </div>

      <textarea
        rows={4}
        value={promptDraft}
        onChange={(e) => setPromptDraft(e.target.value)}
        className="studio-input resize-y font-mono text-xs leading-relaxed"
        aria-label="Editable AI music prompt"
      />

      {concept.negative_prompt && (
        <p className="text-xs text-slate-400">
          <span className="font-semibold text-slate-300">Negative Prompt:</span>{' '}
          {concept.negative_prompt}
        </p>
      )}

      {/* Natural language prompt refinement */}
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          className="studio-input flex-1"
          placeholder="Refine prompt (e.g., 'make it darker, add solo cello, 15 BPM slower')"
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleRefine();
            }
          }}
        />
        <Button variant="cyan" onClick={handleRefine} loading={refining} disabled={!feedback.trim()}>
          <Wand2 className="h-4 w-4" />
          Refine Prompt
        </Button>
      </div>

      {/* Audio Generation Controls */}
      <div className="border-t border-studio-700/70 pt-4">
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="sm:col-span-1">
            <label className="studio-label" htmlFor="gen-track-title">
              Track Title
            </label>
            <input
              id="gen-track-title"
              className="studio-input"
              value={trackTitle}
              onChange={(e) => setTrackTitle(e.target.value)}
            />
          </div>
          <div>
            <label className="studio-label" htmlFor="gen-duration">
              Clip Length
            </label>
            <select
              id="gen-duration"
              className="studio-input"
              value={durationSec}
              onChange={(e) => setDurationSec(Number(e.target.value))}
            >
              {DURATION_OPTIONS.map((sec) => (
                <option key={sec} value={sec}>
                  {sec} sec
                </option>
              ))}
            </select>
            {audioProvider === 'replicate' && durationSec > 30 && (
              <p className="mt-1 text-[11px] text-amber-300">
                Replicate MusicGen caps clips at 30s; metadata will record 30s.
              </p>
            )}
          </div>
          <div className="flex items-end">
            <Button
              className="w-full"
              loading={generating}
              onClick={() =>
                onGenerateAudio({
                  conceptId: concept.concept_id,
                  promptOverride: promptDraft,
                  durationSec,
                  title: trackTitle || concept.title,
                })
              }
            >
              <Play className="h-4 w-4" />
              {generating ? 'Generating Audio...' : 'Generate Audio'}
            </Button>
          </div>
        </div>

        {job && job.status !== 'failed' && (
          <div className="mt-3 space-y-1.5 rounded-xl border border-indigo-400/25 bg-indigo-500/10 p-3">
            <div className="flex items-center justify-between text-xs text-indigo-200">
              <span>
                Status: <strong className="uppercase">{job.status}</strong> ({job.provider})
              </span>
              <span className="tabular-nums">{job.progress_pct}%</span>
            </div>
            <div className="h-1.5 overflow-hidden rounded-full bg-studio-900">
              <div
                className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400 transition-all duration-500"
                style={{ width: `${job.progress_pct}%` }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
