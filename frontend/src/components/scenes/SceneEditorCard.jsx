import { useEffect, useState } from 'react';
import {
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  Layers,
  Pause,
  Pencil,
  Play,
  RotateCcw,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import { resolveBackendUrl } from '../../utils/constants';
import Badge from '../common/Badge';
import Button from '../common/Button';

const SCENE_STATUS_META = {
  not_analyzed: { label: 'Not analyzed', tone: 'slate' },
  analyzed: { label: 'Analyzed', tone: 'indigo' },
  generating: { label: 'Generating', tone: 'amber' },
  completed: { label: 'Completed', tone: 'emerald' },
  failed: { label: 'Failed', tone: 'rose' },
};

const CONCEPT_STATUS_META = {
  waiting: { label: 'Waiting', tone: 'slate' },
  generating: { label: 'Generating', tone: 'amber' },
  completed: { label: 'Completed', tone: 'emerald' },
  failed: { label: 'Failed', tone: 'rose' },
};

export default function SceneEditorCard({
  scene,
  index,
  totalScenes,
  onSuggest,
  suggestingId,
  onGenerateConceptAudio,
  onGenerateAllAudios,
  onSelectTrack,
  selectingTrackId,
  activeConceptJobs,
  batchState,
  onEdit,
  onMove,
  onDelete,
}) {
  const { currentTrack, isPlaying, playTrack } = useAudioPlayer();
  const isAnalyzing = suggestingId === scene.id;
  const concepts = scene.analysis?.concepts || [];
  const emotions = scene.analysis?.emotions || null;

  const [expanded, setExpanded] = useState(
    Boolean(scene.analysis || Object.keys(scene.concept_tracks || {}).length > 0)
  );

  useEffect(() => {
    if (scene.analysis && !expanded) {
      setExpanded(true);
    }
  }, [scene.latest_composition_id]);

  const conceptTracks = scene.concept_tracks || {};
  const conceptJobs = scene.concept_jobs || {};

  const getConceptRuntime = (concept) => {
    const key = `${scene.id}:${concept.concept_id}`;
    const liveJob = activeConceptJobs?.[key];
    const savedJob = conceptJobs[concept.concept_id];
    const effectiveJob = liveJob || savedJob || null;
    const track = conceptTracks[concept.concept_id] || null;
    const isGenerating =
      effectiveJob && (effectiveJob.status === 'queued' || effectiveJob.status === 'processing');

    let status = 'waiting';
    if (isGenerating) {
      status = 'generating';
    } else if (effectiveJob?.status === 'failed' && (!track || liveJob?.status === 'failed')) {
      status = 'failed';
    } else if (track) {
      status = 'completed';
    }

    const isQueuedInBatch =
      batchState?.running && batchState.pendingConceptIds?.includes(concept.concept_id) && !isGenerating;

    return { effectiveJob, track, status, isGenerating, isQueuedInBatch };
  };

  const completedCount = concepts.filter((c) => Boolean(conceptTracks[c.concept_id])).length;
  const missingOrFailedCount = concepts.filter((c) => {
    const rt = getConceptRuntime(c);
    return rt.status === 'waiting' || rt.status === 'failed';
  }).length;
  const anyConceptGenerating = concepts.some((c) => getConceptRuntime(c).isGenerating);
  const isBatchRunning = Boolean(batchState?.running);

  let sceneDisplayStatus = scene.status || 'not_analyzed';
  if (anyConceptGenerating || isBatchRunning) {
    sceneDisplayStatus = 'generating';
  } else if (concepts.length > 0 && completedCount === concepts.length) {
    sceneDisplayStatus = 'completed';
  } else if (completedCount > 0) {
    sceneDisplayStatus = 'completed';
  }
  const sceneStatusInfo = SCENE_STATUS_META[sceneDisplayStatus] || SCENE_STATUS_META.not_analyzed;

  const batchButtonLabel = isBatchRunning
    ? 'Generating Sequentially...'
    : completedCount > 0 && missingOrFailedCount > 0
      ? `Retry Missing / Failed (${missingOrFailedCount})`
      : `Generate All ${concepts.length} Audios`;

  return (
    <div className="ocean-card flex flex-col gap-4 p-5 sm:p-6">
      {/* Header Row */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="ocean">Scene {scene.order_index}</Badge>
            <h4 className="text-base font-semibold text-ink-primary">{scene.title}</h4>
            <Badge tone="slate">{scene.target_duration_sec}s</Badge>
            <Badge tone={sceneStatusInfo.tone}>{sceneStatusInfo.label}</Badge>
            {concepts.length > 0 && (
              <Badge tone={completedCount === concepts.length ? 'emerald' : 'cyan'}>
                {completedCount}/{concepts.length} audios
              </Badge>
            )}
          </div>
          <p className="mt-2 text-sm leading-relaxed text-ink-secondary">{scene.description}</p>
          <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-xs">
            {scene.desired_mood_hint && (
              <span className="font-medium text-ocean-accent">
                Mood hint: {scene.desired_mood_hint}
              </span>
            )}
            {scene.transition_note && (
              <span className="font-medium text-sky-700 dark:text-sky-300">
                Transition: {scene.transition_note}
              </span>
            )}
          </div>
        </div>

        {/* Order, Edit, Delete controls */}
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => onMove(index, -1)}
            disabled={index === 0}
            title="Move scene up"
            aria-label={`Move ${scene.title} up`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ink-primary disabled:opacity-30"
          >
            <ArrowUp className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onMove(index, 1)}
            disabled={index === totalScenes - 1}
            title="Move scene down"
            aria-label={`Move ${scene.title} down`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ink-primary disabled:opacity-30"
          >
            <ArrowDown className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onEdit(scene)}
            title="Edit scene"
            aria-label={`Edit ${scene.title}`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-ocean-soft/60 hover:text-ocean-accent"
          >
            <Pencil className="h-4 w-4" />
          </button>
          <button
            type="button"
            onClick={() => onDelete(scene.id)}
            title="Delete scene"
            aria-label={`Delete ${scene.title}`}
            className="rounded-xl p-1.5 text-ink-muted transition hover:bg-rose-50 hover:text-rose-700 dark:hover:bg-rose-500/15 dark:hover:text-rose-300"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* Quick Mood Summary Pills */}
      {scene.mood_summary?.primary_emotion && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line-subtle bg-surface-card-alt/80 px-3.5 py-2.5 text-xs">
          <Badge tone="ocean">{scene.mood_summary.primary_emotion}</Badge>
          {emotions?.sentiment && <Badge tone="slate">{emotions.sentiment}</Badge>}
          <Badge tone="cyan">{scene.mood_summary.tempo_bpm} BPM</Badge>
          <Badge tone="amber">Energy {scene.mood_summary.intensity_score}/10</Badge>
          <Badge tone="emerald">{scene.mood_summary.key_signature}</Badge>
        </div>
      )}

      {/* Scene Action Row */}
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" loading={isAnalyzing} disabled={isBatchRunning} onClick={() => onSuggest(scene.id)}>
          <Sparkles className="h-3.5 w-3.5" />
          {scene.latest_composition_id ? 'Re-analyze Scene' : 'Analyze Scene'}
        </Button>

        {concepts.length > 0 && (
          <Button
            variant="cyan"
            size="sm"
            loading={isBatchRunning}
            disabled={isAnalyzing || anyConceptGenerating || missingOrFailedCount === 0}
            onClick={() => onGenerateAllAudios(scene)}
          >
            <Layers className="h-3.5 w-3.5" />
            {batchButtonLabel}
          </Button>
        )}

        {scene.latest_composition_id && (
          <Link
            to={`/composer?compositionId=${scene.latest_composition_id}`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface-card px-3 py-1.5 text-xs font-medium text-ink-primary shadow-sm transition hover:border-ocean-400/60 hover:bg-surface-card-alt hover:text-ocean-accent"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Open in Composer
          </Link>
        )}

        {scene.analysis && (
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-ink-secondary transition hover:text-ocean-accent"
          >
            {expanded ? 'Hide concepts' : 'Show concepts'}
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        )}
      </div>

      {/* Expandable All-Concepts List with Individual Audio Controls */}
      {expanded && scene.analysis && (
        <div className="space-y-3 border-t border-line-subtle pt-4">
          {emotions && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="font-semibold text-ink-secondary">Emotions:</span>
              <Badge tone="ocean">{emotions.primary}</Badge>
              {(emotions.secondary || []).map((em) => (
                <Badge key={em} tone="slate">
                  {em}
                </Badge>
              ))}
              <span className="ml-1 text-ink-muted">
                Valence {Math.round((emotions.valence ?? 0.5) * 100)}% • Arousal{' '}
                {Math.round((emotions.arousal ?? 0.5) * 100)}%
              </span>
            </div>
          )}

          <div className="grid gap-3 lg:grid-cols-3">
            {concepts.map((concept) => {
              const { effectiveJob, track, status, isGenerating, isQueuedInBatch } =
                getConceptRuntime(concept);
              const badgeMeta = CONCEPT_STATUS_META[status] || CONCEPT_STATUS_META.waiting;
              const isTrackPlaying = track && currentTrack?.id === track.id && isPlaying;
              const isSelectedForSoundtrack = Boolean(track && scene.selected_track_id === track.id);
              const isSelectingThis = Boolean(track && selectingTrackId === track.id);
              const mp = concept.musical_params || {};

              return (
                <div
                  key={concept.concept_id}
                  className={`flex flex-col gap-2.5 rounded-2xl border p-4 text-xs transition-all duration-200 ${
                    isSelectedForSoundtrack
                      ? 'border-emerald-400 bg-emerald-50/70 ring-1 ring-emerald-400/35 dark:border-emerald-400/70 dark:bg-emerald-500/10'
                      : 'border-line-subtle bg-surface-card-alt/80'
                  }`}
                >
                  {/* Concept Title & Status */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0 flex-1">
                      <h5 className="truncate text-sm font-semibold text-ink-primary">
                        {concept.title}
                      </h5>
                      <p className="text-[11px] text-ink-muted">{concept.style_label}</p>
                    </div>
                    <Badge tone={badgeMeta.tone}>
                      {isQueuedInBatch ? 'Waiting' : badgeMeta.label}
                    </Badge>
                  </div>

                  {/* Genre, Instruments, Tempo */}
                  <div className="flex flex-wrap gap-1">
                    {(concept.genres || []).map((g) => (
                      <Badge key={g} tone="ocean">
                        {g}
                      </Badge>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {(concept.instruments || []).slice(0, 4).map((inst) => (
                      <Badge key={inst} tone="emerald">
                        {inst}
                      </Badge>
                    ))}
                  </div>
                  <p className="text-[11px] text-ink-secondary">
                    <strong className="tabular-nums text-ocean-accent">{mp.tempo_bpm} BPM</strong> •{' '}
                    {mp.key_signature} • Energy {mp.intensity_score}/10
                  </p>

                  <p className="line-clamp-2 rounded-xl border border-line-subtle bg-surface-card p-2.5 font-mono text-[10px] leading-relaxed text-ink-secondary">
                    {concept.audio_prompt}
                  </p>

                  {/* Live Progress */}
                  {isGenerating && effectiveJob && (
                    <div className="space-y-1">
                      <div className="flex justify-between text-[10px] font-medium text-amber-800 dark:text-amber-200">
                        <span>
                          {effectiveJob.provider} • {effectiveJob.duration_sec || scene.target_duration_sec}s
                        </span>
                        <span className="tabular-nums">{effectiveJob.progress_pct}%</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-ocean-100 dark:bg-navy-800">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-amber-400 to-ocean-500 transition-all duration-500"
                          style={{ width: `${effectiveJob.progress_pct}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Failed Error */}
                  {status === 'failed' && effectiveJob?.error_message && (
                    <p className="rounded-xl border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-[10px] text-rose-800 dark:border-rose-500/30 dark:bg-rose-500/10 dark:text-rose-200">
                      {effectiveJob.error_message}
                    </p>
                  )}

                  {/* Inline Player & Download */}
                  {track && (
                    <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-2.5 py-2 dark:border-emerald-500/25 dark:bg-emerald-500/10">
                      <button
                        type="button"
                        onClick={() => playTrack(track)}
                        aria-label={isTrackPlaying ? `Pause ${track.title}` : `Play ${track.title}`}
                        className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-r from-emerald-500 to-ocean-500 text-white shadow transition hover:scale-105"
                      >
                        {isTrackPlaying ? (
                          <Pause className="h-3.5 w-3.5 fill-current" />
                        ) : (
                          <Play className="ml-0.5 h-3.5 w-3.5 fill-current" />
                        )}
                      </button>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[11px] font-semibold text-ink-primary">
                          {track.metadata?.duration_sec}s • {track.metadata?.provider}
                        </p>
                        <p className="truncate text-[10px] text-ink-secondary">
                          {track.metadata?.bpm} BPM • {track.metadata?.key_signature}
                        </p>
                      </div>
                      {track.download_url && (
                        <a
                          href={resolveBackendUrl(track.download_url)}
                          download
                          title={`Download ${track.storage?.extension?.toUpperCase() || 'WAV'}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-line bg-surface-card px-2 py-1 text-[10px] font-medium text-ink-primary transition hover:border-ocean-400/60 hover:text-ocean-accent"
                        >
                          <Download className="h-3 w-3" />
                          {track.storage?.extension?.toUpperCase() || 'WAV'}
                        </a>
                      )}
                    </div>
                  )}

                  {/* Generate / Retry / Regenerate & Select for Soundtrack */}
                  <div className="mt-auto space-y-1.5 pt-1">
                    {track && onSelectTrack && status !== 'failed' && !isGenerating && (
                      <Button
                        variant={isSelectedForSoundtrack ? 'cyan' : 'secondary'}
                        size="sm"
                        className="w-full"
                        loading={isSelectingThis}
                        disabled={isSelectedForSoundtrack}
                        onClick={() => onSelectTrack(scene.id, track.id)}
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {isSelectedForSoundtrack ? 'Selected for Soundtrack' : 'Use for Soundtrack'}
                      </Button>
                    )}
                    <Button
                      variant={status === 'failed' ? 'danger' : track ? 'secondary' : 'primary'}
                      size="sm"
                      className="w-full"
                      loading={isGenerating}
                      disabled={isAnalyzing || (isBatchRunning && !isGenerating)}
                      onClick={() => onGenerateConceptAudio({ scene, concept })}
                    >
                      {status === 'failed' ? (
                        <RotateCcw className="h-3.5 w-3.5" />
                      ) : (
                        <Play className="h-3.5 w-3.5" />
                      )}
                      {isGenerating
                        ? 'Generating...'
                        : status === 'failed'
                          ? 'Retry Audio'
                          : track
                            ? 'Regenerate Audio'
                            : 'Generate Audio'}
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
