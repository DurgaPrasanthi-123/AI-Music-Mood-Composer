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
    <div className="ocean-card space-y-4 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
            <Wand2 className="h-4 w-4" />
          </span>
          <h3 className="text-base font-semibold text-ink-primary">AI Music Generation Prompt</h3>
        </div>
        <Button variant="secondary" size="sm" onClick={handleCopy}>
          {copied ? (
            <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
          ) : (
            <Copy className="h-3.5 w-3.5" />
          )}
          {copied ? 'Copied!' : 'Copy Prompt'}
        </Button>
      </div>

      <textarea
        rows={4}
        value={promptDraft}
        onChange={(e) => setPromptDraft(e.target.value)}
        className="ocean-input resize-y font-mono text-xs leading-relaxed"
        aria-label="Editable AI music prompt"
      />

      {concept.negative_prompt && (
        <p className="rounded-xl border border-line-subtle bg-surface-card-alt/70 px-3.5 py-2 text-xs text-ink-secondary">
          <span className="font-semibold text-ink-primary">Negative Prompt:</span>{' '}
          {concept.negative_prompt}
        </p>
      )}

      {/* Natural language prompt refinement */}
      <div className="flex flex-col gap-2.5 sm:flex-row">
        <input
          className="ocean-input flex-1"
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
      <div className="rounded-2xl border border-ocean-200/80 bg-ocean-soft/35 p-4 dark:border-ocean-400/25 dark:bg-ocean-500/10">
        <div className="grid gap-3.5 sm:grid-cols-2 md:grid-cols-3 md:items-end">
          <div>
            <label className="ocean-label" htmlFor="gen-track-title">
              Track Title
            </label>
            <input
              id="gen-track-title"
              className="ocean-input bg-surface-card"
              value={trackTitle}
              onChange={(e) => setTrackTitle(e.target.value)}
            />
          </div>
          <div>
            <label className="ocean-label" htmlFor="gen-duration">
              Clip Length
            </label>
            <select
              id="gen-duration"
              className="ocean-input bg-surface-card"
              value={durationSec}
              onChange={(e) => setDurationSec(Number(e.target.value))}
            >
              {DURATION_OPTIONS.map((sec) => (
                <option key={sec} value={sec} className="bg-surface-card text-ink-primary">
                  {sec} sec
                </option>
              ))}
            </select>
            {audioProvider === 'replicate' && durationSec > 30 && (
              <p className="mt-1 text-[11px] font-medium text-amber-700 dark:text-amber-300">
                Replicate MusicGen caps clips at 30s; metadata will record 30s.
              </p>
            )}
          </div>
          <div className="flex items-end sm:col-span-2 md:col-span-1">
            <Button
              size="lg"
              className="w-full py-3 text-sm font-semibold shadow-ocean-lg"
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
              <Play className="h-4 w-4 fill-current" />
              {generating ? 'Generating Audio...' : 'Generate Audio'}
            </Button>
          </div>
        </div>

        {job && job.status !== 'failed' && (
          <div className="mt-3.5 space-y-1.5 rounded-xl border border-ocean-200 bg-surface-card p-3 shadow-sm dark:border-ocean-400/25">
            <div className="flex items-center justify-between text-xs font-medium text-ocean-800 dark:text-ocean-200">
              <span>
                Status: <strong className="uppercase">{job.status}</strong> ({job.provider})
              </span>
              <span className="tabular-nums">{job.progress_pct}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-ocean-100 dark:bg-navy-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-ocean-600 to-sky-400 transition-all duration-500"
                style={{ width: `${job.progress_pct}%` }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
