import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Disc3,
  Download,
  GitMerge,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Save,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { useAudioPlayer } from '../../context/AudioPlayerContext';
import { resolveBackendUrl } from '../../utils/constants';
import { formatDuration } from '../../utils/formatDuration';
import Badge from '../common/Badge';
import Button from '../common/Button';

const TRANSITION_OPTIONS = [
  { value: 'crossfade', label: 'Crossfade', maxDur: 6 },
  { value: 'smooth_fade', label: 'Smooth fade', maxDur: 6 },
  { value: 'silence_break', label: 'Silence break', maxDur: 5 },
  { value: 'tempo_ramp', label: 'Tempo ramp (blend)', maxDur: 4 },
  { value: 'energy_shift', label: 'Energy shift (blend)', maxDur: 4 },
  { value: 'harmonic_bridge', label: 'Harmonic bridge (blend)', maxDur: 4 },
];

const getMaxDuration = (type) =>
  TRANSITION_OPTIONS.find((o) => o.value === type)?.maxDur || 6;

const normalizeMap = (obj) =>
  JSON.stringify(
    Object.keys(obj || {})
      .sort()
      .reduce((acc, k) => {
        acc[k] = obj[k];
        return acc;
      }, {})
  );

export default function SoundtrackBuilderCard({
  project,
  scenes,
  continuityPlan,
  soundtrackSettings,
  onSaveSettings,
  savingSettings,
  onGenerateSoundtrack,
  generating,
}) {
  const { currentTrack, isPlaying, playTrack } = useAudioPlayer();

  const [title, setTitle] = useState(
    project?.final_soundtrack?.title || `${project?.title || 'Project'} — Complete Soundtrack`
  );
  const [sceneVolumes, setSceneVolumes] = useState(soundtrackSettings?.scene_volumes || {});
  const [transitionOverrides, setTransitionOverrides] = useState(
    soundtrackSettings?.transition_overrides || {}
  );
  const [saveFeedback, setSaveFeedback] = useState('');

  useEffect(() => {
    setTitle(
      project?.final_soundtrack?.title || `${project?.title || 'Project'} — Complete Soundtrack`
    );
  }, [project?.id, project?.title, project?.final_soundtrack?.title]);

  useEffect(() => {
    setSceneVolumes(soundtrackSettings?.scene_volumes || {});
    setTransitionOverrides(soundtrackSettings?.transition_overrides || {});
  }, [project?.id, soundtrackSettings?.updated_at]);

  const transitionsByPair = useMemo(() => {
    const map = {};
    (continuityPlan?.transitions || []).forEach((tr) => {
      map[`${tr.from_scene_id}:${tr.to_scene_id}`] = tr;
    });
    return map;
  }, [continuityPlan]);

  if (!project || scenes.length === 0) return null;

  const missingScenes = scenes.filter((s) => !s.selected_track);
  const canGenerate = scenes.length >= 2 && missingScenes.length === 0 && !generating;

  const getSceneVolume = (sceneId) => {
    const v = sceneVolumes[sceneId];
    return typeof v === 'number' ? v : 100;
  };

  const setSceneVolume = (sceneId, val) => {
    setSaveFeedback('');
    setSceneVolumes((prev) => ({ ...prev, [sceneId]: Math.max(0, Math.min(150, Number(val))) }));
  };

  const getPairSettings = (fromScene, toScene) => {
    const pairKey = `${fromScene.id}:${toScene.id}`;
    const rec = transitionsByPair[pairKey];
    const recType = rec?.transition_type || 'crossfade';
    const recDur = Number(rec?.recommended_duration_sec || 3);
    const recLabel = rec?.transition_label || 'Crossfade';
    const ov = transitionOverrides[pairKey];
    const activeType = ov?.transition_type || recType;
    const activeDur = ov ? Number(ov.duration_sec) : recDur;
    return { pairKey, recType, recDur, recLabel, activeType, activeDur, isCustom: Boolean(ov) };
  };

  const updatePairOverride = (fromScene, toScene, patch) => {
    setSaveFeedback('');
    const info = getPairSettings(fromScene, toScene);
    const nextType = patch.transition_type ?? info.activeType;
    const maxDur = getMaxDuration(nextType);
    const rawDur = patch.duration_sec ?? info.activeDur;
    const clampedDur = Math.max(0.5, Math.min(maxDur, Number(rawDur)));
    setTransitionOverrides((prev) => ({
      ...prev,
      [info.pairKey]: { transition_type: nextType, duration_sec: Number(clampedDur.toFixed(1)) },
    }));
  };

  const restoreRecommended = (pairKey) => {
    setSaveFeedback('');
    setTransitionOverrides((prev) => {
      const next = { ...prev };
      delete next[pairKey];
      return next;
    });
  };

  // Detect unsaved changes relative to persisted soundtrackSettings
  const savedVols = soundtrackSettings?.scene_volumes || {};
  const savedOvs = soundtrackSettings?.transition_overrides || {};
  const hasUnsavedChanges =
    normalizeMap(sceneVolumes) !== normalizeMap(savedVols) ||
    normalizeMap(transitionOverrides) !== normalizeMap(savedOvs);

  // Detect settings changed since the last rendered final soundtrack
  const fs = project.final_soundtrack || null;
  const changedSinceRender = useMemo(() => {
    if (!fs) return false;
    for (const sRef of fs.included_scenes || []) {
      if (getSceneVolume(sRef.scene_id) !== (sRef.volume_pct ?? 100)) return true;
    }
    for (const trRef of fs.applied_transitions || []) {
      const fromScene = scenes.find((s) => s.id === trRef.from_scene_id);
      const toScene = scenes.find((s) => s.id === trRef.to_scene_id);
      if (!fromScene || !toScene) return true;
      const cur = getPairSettings(fromScene, toScene);
      if (cur.activeType !== trRef.transition_type) return true;
      const refReq = trRef.requested_duration_sec ?? trRef.applied_duration_sec;
      if (Math.abs(cur.activeDur - refReq) > 0.05) return true;
    }
    return false;
  }, [fs, scenes, sceneVolumes, transitionOverrides, transitionsByPair]);

  // Calculate live estimated duration accounting for overlaps & silence gaps
  const rawTotalSec = scenes.reduce(
    (sum, s) => sum + (s.selected_track?.metadata?.duration_sec || s.target_duration_sec || 0),
    0
  );
  let deltaSec = 0;
  for (let i = 0; i < scenes.length - 1; i += 1) {
    const info = getPairSettings(scenes[i], scenes[i + 1]);
    if (info.activeType === 'silence_break') {
      deltaSec += Math.min(info.activeDur, 5);
    } else if (info.activeType === 'smooth_fade') {
      deltaSec += 0.2;
    } else {
      const aDur = scenes[i].selected_track?.metadata?.duration_sec || scenes[i].target_duration_sec || 10;
      const bDur = scenes[i + 1].selected_track?.metadata?.duration_sec || scenes[i + 1].target_duration_sec || 10;
      const cap = info.activeType === 'crossfade' ? 6 : 4;
      deltaSec -= Math.min(info.activeDur, aDur * 0.35, bDur * 0.35, cap);
    }
  }
  const estimatedTotalSec = Math.max(1, Math.round(rawTotalSec + deltaSec));

  const fsPlayerTrack = fs
    ? {
        id: fs.library_track_id || fs.id,
        title: fs.title,
        stream_url: fs.stream_url,
        download_url: fs.download_url,
        metadata: {
          duration_sec: fs.duration_sec,
          primary_emotion: 'Complete Soundtrack',
          bpm: 'Mixed',
          key_signature: `${fs.scene_count} scenes`,
        },
      }
    : null;
  const isFinalPlaying = fsPlayerTrack && currentTrack?.id === fsPlayerTrack.id && isPlaying;

  const handleSaveOnly = async () => {
    setSaveFeedback('');
    await onSaveSettings({
      scene_volumes: sceneVolumes,
      transition_overrides: transitionOverrides,
    });
    setSaveFeedback('Editing settings saved.');
  };

  const handleGenerateClick = async () => {
    setSaveFeedback('');
    await onGenerateSoundtrack({
      title: title.trim() || undefined,
      scene_volumes: sceneVolumes,
      transition_overrides: transitionOverrides,
    });
  };

  return (
    <div className="studio-card space-y-5 border-indigo-400/30 p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Disc3 className="h-5 w-5 text-indigo-400" />
            <h3 className="text-base font-semibold text-white">Complete Soundtrack Builder</h3>
            <Badge tone="cyan">~{formatDuration(estimatedTotalSec)} est.</Badge>
            {hasUnsavedChanges && <Badge tone="amber">Unsaved settings</Badge>}
            {!hasUnsavedChanges && changedSinceRender && (
              <Badge tone="violet">Changed since last render</Badge>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Adjust per-scene volume (0%–150%) and manual transitions, then combine. Original scene WAV files are never modified.
          </p>
        </div>
        <Badge tone={continuityPlan ? 'emerald' : 'slate'}>
          {continuityPlan ? `Transitions: ${continuityPlan.source}` : 'Transitions: local fallback'}
        </Badge>
      </div>

      {/* Soundtrack Title & Primary Actions */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label className="studio-label" htmlFor="soundtrack-title">
            Soundtrack Title
          </label>
          <input
            id="soundtrack-title"
            className="studio-input"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Project Complete Soundtrack"
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            loading={savingSettings}
            disabled={!hasUnsavedChanges || savingSettings}
            onClick={handleSaveOnly}
          >
            <Save className="h-4 w-4" />
            Save Settings
          </Button>
          <Button
            loading={generating}
            disabled={!canGenerate}
            onClick={handleGenerateClick}
          >
            {fs ? <RefreshCw className="h-4 w-4" /> : <Disc3 className="h-4 w-4" />}
            {generating
              ? 'Combining WAV...'
              : fs
                ? 'Regenerate Soundtrack'
                : 'Generate Complete Soundtrack'}
          </Button>
        </div>
      </div>

      {saveFeedback && (
        <p className="flex items-center gap-1.5 text-xs text-emerald-300">
          <CheckCircle2 className="h-3.5 w-3.5" /> {saveFeedback}
        </p>
      )}

      {/* Missing Audio Warning */}
      {missingScenes.length > 0 && (
        <div className="flex items-start gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <p className="font-semibold">Selected audio required for every scene before combining:</p>
            <p className="mt-0.5">
              Missing: {missingScenes.map((s) => `Scene ${s.order_index} (${s.title})`).join(', ')}
            </p>
          </div>
        </div>
      )}

      {scenes.length < 2 && (
        <p className="text-xs text-slate-400">Add at least 2 scenes to stitch a complete soundtrack.</p>
      )}

      {/* Ordered Scenes with Volume Sliders & Manual Transition Controls */}
      <div className="space-y-2.5">
        {scenes.map((scene, idx) => {
          const track = scene.selected_track || null;
          const isScenePlaying = track && currentTrack?.id === track.id && isPlaying;
          const vol = getSceneVolume(scene.id);
          const nextScene = scenes[idx + 1];
          const trInfo = nextScene ? getPairSettings(scene, nextScene) : null;

          return (
            <div key={scene.id} className="space-y-2">
              <div className="rounded-xl border border-studio-700/70 bg-studio-950/75 px-3.5 py-3 text-xs">
                <div className="flex flex-wrap items-center gap-3">
                  <Badge tone="indigo">S{scene.order_index}</Badge>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold text-white">{scene.title}</p>
                    {track ? (
                      <p className="truncate text-[11px] text-emerald-300">
                        {track.title} • {track.metadata?.duration_sec}s • {track.metadata?.bpm} BPM
                      </p>
                    ) : (
                      <p className="text-[11px] text-amber-300">No audio selected yet</p>
                    )}
                  </div>

                  {/* Per-scene volume control (applied during final soundtrack generation) */}
                  <div className="flex w-full items-center gap-2 sm:w-auto">
                    <button
                      type="button"
                      onClick={() => setSceneVolume(scene.id, vol === 0 ? 100 : 0)}
                      title={vol === 0 ? 'Unmute scene (100%)' : 'Mute scene (0%)'}
                      className="rounded p-1 text-slate-400 hover:bg-studio-800 hover:text-white"
                    >
                      {vol === 0 ? (
                        <VolumeX className="h-3.5 w-3.5 text-rose-400" />
                      ) : (
                        <Volume2 className="h-3.5 w-3.5 text-cyan-400" />
                      )}
                    </button>
                    <input
                      type="range"
                      min={0}
                      max={150}
                      step={5}
                      value={vol}
                      onChange={(e) => setSceneVolume(scene.id, Number(e.target.value))}
                      aria-label={`Volume for Scene ${scene.order_index} (${scene.title})`}
                      className="h-1.5 w-28 cursor-pointer appearance-none rounded-full bg-studio-700 accent-cyan-400 sm:w-32"
                    />
                    <span className="w-10 text-right font-mono text-[11px] tabular-nums text-slate-200">
                      {vol}%
                    </span>
                    {vol !== 100 && (
                      <button
                        type="button"
                        onClick={() => setSceneVolume(scene.id, 100)}
                        title="Reset volume to 100%"
                        className="rounded p-1 text-slate-500 hover:bg-studio-800 hover:text-white"
                      >
                        <RotateCcw className="h-3 w-3" />
                      </button>
                    )}
                  </div>

                  {track && (
                    <button
                      type="button"
                      onClick={() => playTrack(track)}
                      aria-label={isScenePlaying ? `Pause ${track.title}` : `Preview ${track.title}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-studio-600 bg-studio-800 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-indigo-400/50 hover:text-white"
                    >
                      {isScenePlaying ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />}
                      {isScenePlaying ? 'Pause' : 'Preview'}
                    </button>
                  )}
                </div>
              </div>

              {/* Manual Transition Editor */}
              {nextScene && trInfo && (
                <div className="flex flex-wrap items-center gap-2 rounded-lg border border-dashed border-cyan-400/25 bg-studio-900/60 px-3 py-2 text-[11px]">
                  <GitMerge className="h-3.5 w-3.5 shrink-0 text-cyan-400" />
                  <span className="font-medium text-slate-300">
                    S{scene.order_index}→S{nextScene.order_index}
                  </span>
                  <select
                    value={trInfo.activeType}
                    onChange={(e) =>
                      updatePairOverride(scene, nextScene, { transition_type: e.target.value })
                    }
                    aria-label={`Transition type between Scene ${scene.order_index} and Scene ${nextScene.order_index}`}
                    className="rounded-md border border-studio-600 bg-studio-950 px-2 py-1 text-[11px] text-slate-100 focus:border-cyan-400 focus:outline-none"
                  >
                    {TRANSITION_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                  <input
                    type="range"
                    min={0.5}
                    max={getMaxDuration(trInfo.activeType)}
                    step={0.5}
                    value={Math.min(trInfo.activeDur, getMaxDuration(trInfo.activeType))}
                    onChange={(e) =>
                      updatePairOverride(scene, nextScene, { duration_sec: Number(e.target.value) })
                    }
                    aria-label={`Transition duration between Scene ${scene.order_index} and Scene ${nextScene.order_index}`}
                    className="h-1.5 w-24 cursor-pointer appearance-none rounded-full bg-studio-700 accent-indigo-400"
                  />
                  <span className="font-mono tabular-nums text-cyan-200">{trInfo.activeDur.toFixed(1)}s</span>
                  <span className="text-slate-500">
                    (rec: {trInfo.recLabel} {trInfo.recDur}s)
                  </span>
                  {trInfo.isCustom && (
                    <button
                      type="button"
                      onClick={() => restoreRecommended(trInfo.pairKey)}
                      className="ml-auto inline-flex items-center gap-1 rounded-md border border-studio-600 bg-studio-800 px-2 py-0.5 text-[10px] font-medium text-indigo-200 hover:bg-studio-700"
                    >
                      <RotateCcw className="h-3 w-3" />
                      Restore recommended
                    </button>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Review Summary Strip */}
      <div className="rounded-xl border border-studio-700/70 bg-studio-950/60 px-3.5 py-2.5 text-[11px] text-slate-300">
        <span className="font-semibold text-slate-200">Mix Summary: </span>
        {scenes.map((s, i) => (
          <span key={s.id}>
            {i > 0 && ' · '}S{s.order_index}: {getSceneVolume(s.id)}%
          </span>
        ))}
        <span className="text-slate-500"> · Est. final length: {formatDuration(estimatedTotalSec)}</span>
      </div>

      {/* Final Combined Soundtrack Player & Download */}
      {fs && (
        <div className="space-y-3 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() => playTrack(fsPlayerTrack)}
              aria-label={isFinalPlaying ? 'Pause final soundtrack' : 'Play final soundtrack'}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-white shadow-lg shadow-emerald-500/20 transition hover:scale-105"
            >
              {isFinalPlaying ? <Pause className="h-5 w-5" /> : <Play className="ml-0.5 h-5 w-5" />}
            </button>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <p className="truncate text-sm font-semibold text-white">{fs.title}</p>
                <Badge tone="emerald">Final Soundtrack</Badge>
              </div>
              <p className="text-xs text-slate-300">
                Actual duration: <strong>{formatDuration(fs.duration_sec)}</strong> ({fs.duration_sec}s) •{' '}
                {fs.scene_count} scenes • {(fs.file_size_bytes / 1024 / 1024).toFixed(2)} MB WAV • Saved in GridFS &amp; Library
              </p>
            </div>
            {fs.download_url && (
              <a
                href={resolveBackendUrl(fs.download_url)}
                download
                className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-400/40 bg-studio-900 px-3.5 py-2 text-xs font-semibold text-cyan-200 transition hover:bg-studio-800"
              >
                <Download className="h-4 w-4" />
                Download WAV
              </a>
            )}
          </div>

          {fs.applied_transitions?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 border-t border-emerald-500/20 pt-2.5 text-[11px]">
              {fs.applied_transitions.map((t, idx) => (
                <Badge key={idx} tone={t.was_clamped ? 'amber' : 'cyan'}>
                  S{t.from_order_index}→S{t.to_order_index}: {t.transition_label}
                  {t.requested_duration_sec != null && Math.abs(t.requested_duration_sec - t.applied_duration_sec) > 0.05
                    ? ` (req ${t.requested_duration_sec}s → applied ${t.applied_duration_sec}s)`
                    : ` (${t.applied_duration_sec}s)`}
                  {t.is_custom ? ' • custom' : ''}
                </Badge>
              ))}
            </div>
          )}

          {fs.included_scenes?.length > 0 && (
            <div className="flex flex-wrap gap-1.5 text-[11px] text-slate-300">
              {fs.included_scenes.map((sc) => (
                <Badge key={sc.scene_id} tone="slate">
                  S{sc.order_index} vol: {sc.volume_pct ?? 100}%
                </Badge>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
