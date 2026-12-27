import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, GitMerge, Plus } from 'lucide-react';
import { audioApi } from '../api/audioApi';
import { projectsApi } from '../api/projectsApi';
import Badge from '../components/common/Badge';
import Button from '../components/common/Button';
import EmptyState from '../components/common/EmptyState';
import ErrorBanner from '../components/common/ErrorBanner';
import Loader from '../components/common/Loader';
import Modal from '../components/common/Modal';
import SceneEditorCard from '../components/scenes/SceneEditorCard';
import SceneMoodArc from '../components/scenes/SceneMoodArc';
import SceneTransitionConnector from '../components/scenes/SceneTransitionConnector';
import SoundtrackBuilderCard from '../components/scenes/SoundtrackBuilderCard';

const DURATION_OPTIONS = [10, 15, 20, 30, 45, 60];

const EMPTY_FORM = {
  title: '',
  description: '',
  target_duration_sec: 30,
  desired_mood_hint: '',
  transition_note: '',
};

const conceptKey = (sceneId, conceptId) => `${sceneId}:${conceptId}`;

export default function ProjectDetailPage() {
  const { projectId } = useParams();
  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editingScene, setEditingScene] = useState(null);
  const [saving, setSaving] = useState(false);
  const [suggestingId, setSuggestingId] = useState(null);
  const [planningContinuity, setPlanningContinuity] = useState(false);
  const [selectingTrackId, setSelectingTrackId] = useState(null);
  const [savingSettings, setSavingSettings] = useState(false);
  const [generatingSoundtrack, setGeneratingSoundtrack] = useState(false);
  const [sceneForm, setSceneForm] = useState(EMPTY_FORM);

  // Per-concept async audio generation jobs keyed by `${sceneId}:${conceptId}`
  const [activeConceptJobs, setActiveConceptJobs] = useState({});
  // Per-scene sequential batch queue state keyed by sceneId
  const [batchStates, setBatchStates] = useState({});
  const timersRef = useRef({});
  const mountedRef = useRef(true);

  const stopJobTimer = useCallback((key) => {
    if (timersRef.current[key]) {
      clearInterval(timersRef.current[key]);
      delete timersRef.current[key];
    }
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    const timers = timersRef.current;
    return () => {
      mountedRef.current = false;
      Object.values(timers).forEach(clearInterval);
    };
  }, []);

  const loadDetail = useCallback(async (showSpinner = true) => {
    if (showSpinner) setLoading(true);
    try {
      const detail = await projectsApi.getDetail(projectId);
      if (mountedRef.current) setProject(detail);
      return detail;
    } catch (err) {
      if (mountedRef.current) setError(err.message);
      return null;
    } finally {
      if (showSpinner && mountedRef.current) setLoading(false);
    }
  }, [projectId]);

  const pollConceptJob = useCallback(
    (sceneId, conceptId, initialJob) => {
      const key = conceptKey(sceneId, conceptId);
      stopJobTimer(key);
      if (mountedRef.current) {
        setActiveConceptJobs((prev) => ({ ...prev, [key]: initialJob }));
      }

      return new Promise((resolve) => {
        let attempts = 0;
        timersRef.current[key] = setInterval(async () => {
          attempts += 1;
          try {
            const latest = await audioApi.getJob(initialJob.id);
            if (mountedRef.current) {
              setActiveConceptJobs((prev) => ({ ...prev, [key]: latest }));
            }
            if (latest.status === 'completed' || latest.status === 'failed') {
              stopJobTimer(key);
              await loadDetail(false);
              if (latest.status === 'completed' && mountedRef.current) {
                setActiveConceptJobs((prev) => {
                  const next = { ...prev };
                  delete next[key];
                  return next;
                });
              }
              resolve(latest);
            } else if (attempts > 60) {
              stopJobTimer(key);
              if (mountedRef.current) {
                setError('Audio generation timed out. Refresh to check status.');
              }
              resolve({ status: 'failed', error_message: 'Timed out' });
            }
          } catch (err) {
            stopJobTimer(key);
            if (mountedRef.current) {
              setError(err.message);
              setActiveConceptJobs((prev) => ({
                ...prev,
                [key]: { ...initialJob, status: 'failed', error_message: err.message },
              }));
            }
            resolve({ status: 'failed', error_message: err.message });
          }
        }, 2000);
      });
    },
    [loadDetail, stopJobTimer]
  );

  useEffect(() => {
    loadDetail(true).then((detail) => {
      // Resume polling any in-flight per-concept generation jobs after page refresh
      (detail?.scenes || []).forEach((s) => {
        Object.entries(s.concept_jobs || {}).forEach(([cid, job]) => {
          if (job && (job.status === 'queued' || job.status === 'processing')) {
            pollConceptJob(s.id, cid, job);
          }
        });
      });
    });
  }, [loadDetail, pollConceptJob]);

  const openAddModal = () => {
    setEditingScene(null);
    setSceneForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEditModal = (scene) => {
    setEditingScene(scene);
    setSceneForm({
      title: scene.title || '',
      description: scene.description || '',
      target_duration_sec: DURATION_OPTIONS.includes(scene.target_duration_sec)
        ? scene.target_duration_sec
        : 30,
      desired_mood_hint: scene.desired_mood_hint || '',
      transition_note: scene.transition_note || '',
    });
    setModalOpen(true);
  };

  const handleSaveScene = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      if (editingScene) {
        await projectsApi.updateScene(projectId, editingScene.id, sceneForm);
      } else {
        await projectsApi.addScene(projectId, sceneForm);
      }
      setSceneForm(EMPTY_FORM);
      setEditingScene(null);
      setModalOpen(false);
      await loadDetail(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleMoveScene = async (index, direction) => {
    const scenes = project?.scenes || [];
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= scenes.length) return;
    const current = scenes[index];
    const swap = scenes[targetIdx];
    try {
      await Promise.all([
        projectsApi.updateScene(projectId, current.id, { order_index: swap.order_index }),
        projectsApi.updateScene(projectId, swap.id, { order_index: current.order_index }),
      ]);
      await loadDetail(false);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSuggest = async (sceneId) => {
    setSuggestingId(sceneId);
    setError('');
    try {
      await projectsApi.suggestSceneMusic(projectId, sceneId, {
        preferences: { num_concepts: 3, vocal_mode: 'instrumental' },
      });
      await loadDetail(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSuggestingId(null);
    }
  };

  const handleGenerateContinuityPlan = async () => {
    setPlanningContinuity(true);
    setError('');
    try {
      const plan = await projectsApi.generateContinuityPlan(projectId);
      setProject((prev) => (prev ? { ...prev, continuity_plan: plan } : prev));
    } catch (err) {
      setError(err.message);
    } finally {
      setPlanningContinuity(false);
    }
  };

  const handleSelectConceptTrack = async (sceneId, trackId) => {
    setSelectingTrackId(trackId);
    setError('');
    try {
      await projectsApi.updateScene(projectId, sceneId, { selected_track_id: trackId });
      await loadDetail(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSelectingTrackId(null);
    }
  };

  const handleSaveSoundtrackSettings = async (payload) => {
    setSavingSettings(true);
    setError('');
    try {
      const saved = await projectsApi.saveSoundtrackSettings(projectId, payload);
      setProject((prev) => (prev ? { ...prev, soundtrack_settings: saved } : prev));
    } catch (err) {
      setError(err.message);
      throw err;
    } finally {
      setSavingSettings(false);
    }
  };

  const handleGenerateSoundtrack = async (payload) => {
    setGeneratingSoundtrack(true);
    setError('');
    try {
      const body = typeof payload === 'string' ? { title: payload } : (payload || {});
      const fs = await projectsApi.generateSoundtrack(projectId, body);
      setProject((prev) =>
        prev
          ? {
              ...prev,
              final_soundtrack: fs,
              soundtrack_settings: {
                scene_volumes: body.scene_volumes ?? prev.soundtrack_settings?.scene_volumes ?? {},
                transition_overrides:
                  body.transition_overrides ?? prev.soundtrack_settings?.transition_overrides ?? {},
                updated_at: fs.updated_at,
              },
            }
          : prev
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setGeneratingSoundtrack(false);
    }
  };

  const generateSingleConcept = useCallback(
    async ({ scene, concept }) => {
      if (!scene?.latest_composition_id || !concept) return null;
      const key = conceptKey(scene.id, concept.concept_id);
      try {
        const initialJob = await audioApi.generate({
          composition_id: scene.latest_composition_id,
          concept_id: concept.concept_id,
          prompt_override: concept.audio_prompt,
          duration_sec: scene.target_duration_sec,
          title: `${scene.title} — ${concept.title}`,
          project_id: projectId,
          scene_id: scene.id,
        });
        return await pollConceptJob(scene.id, concept.concept_id, initialJob);
      } catch (err) {
        if (mountedRef.current) {
          setError(err.message);
          setActiveConceptJobs((prev) => ({
            ...prev,
            [key]: { status: 'failed', error_message: err.message, progress_pct: 0 },
          }));
        }
        return { status: 'failed', error_message: err.message };
      }
    },
    [pollConceptJob, projectId]
  );

  const handleGenerateConceptAudio = async ({ scene, concept }) => {
    setError('');
    await generateSingleConcept({ scene, concept });
  };

  // Generates only missing or failed concept tracks SEQUENTIALLY to avoid CPU spikes
  const handleGenerateAllAudios = async (scene) => {
    const concepts = scene.analysis?.concepts || [];
    const existingTracks = scene.concept_tracks || {};
    const existingJobs = scene.concept_jobs || {};

    const targets = concepts.filter((c) => {
      const hasTrack = Boolean(existingTracks[c.concept_id]);
      const liveFailed = activeConceptJobs[conceptKey(scene.id, c.concept_id)]?.status === 'failed';
      const savedFailed = existingJobs[c.concept_id]?.status === 'failed';
      return !hasTrack || liveFailed || savedFailed;
    });

    if (targets.length === 0) return;

    setError('');
    setBatchStates((prev) => ({
      ...prev,
      [scene.id]: {
        running: true,
        pendingConceptIds: targets.map((c) => c.concept_id),
      },
    }));

    try {
      for (const concept of targets) {
        if (!mountedRef.current) break;
        await generateSingleConcept({ scene, concept });
        if (mountedRef.current) {
          setBatchStates((prev) => ({
            ...prev,
            [scene.id]: {
              running: true,
              pendingConceptIds: (prev[scene.id]?.pendingConceptIds || []).filter(
                (id) => id !== concept.concept_id
              ),
            },
          }));
        }
      }
    } finally {
      if (mountedRef.current) {
        setBatchStates((prev) => {
          const next = { ...prev };
          delete next[scene.id];
          return next;
        });
      }
    }
  };

  const handleDeleteScene = async (sceneId) => {
    Object.keys(timersRef.current)
      .filter((k) => k.startsWith(`${sceneId}:`))
      .forEach(stopJobTimer);
    try {
      await projectsApi.removeScene(projectId, sceneId);
      setActiveConceptJobs((prev) => {
        const next = { ...prev };
        Object.keys(next)
          .filter((k) => k.startsWith(`${sceneId}:`))
          .forEach((k) => delete next[k]);
        return next;
      });
      await loadDetail(false);
    } catch (err) {
      setError(err.message);
    }
  };

  if (loading) return <Loader label="Loading storyboard..." />;

  const scenes = project?.scenes || [];
  const analyzedCount = scenes.filter((s) => s.latest_composition_id).length;
  const totalGeneratedAudios = scenes.reduce(
    (sum, s) => sum + Object.keys(s.concept_tracks || {}).length,
    0
  );
  const continuityPlan = project?.continuity_plan || null;
  const transitionsByPair = {};
  (continuityPlan?.transitions || []).forEach((tr) => {
    transitionsByPair[`${tr.from_scene_id}:${tr.to_scene_id}`] = tr;
  });

  return (
    <div className="space-y-6 sm:space-y-7">
      <div className="space-y-3">
        <Link
          to="/projects"
          className="inline-flex items-center gap-1.5 rounded-lg text-xs font-medium text-ink-secondary transition hover:text-ocean-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to Projects
        </Link>
        {project && (
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-2xl font-bold tracking-tight text-ink-primary sm:text-3xl">
                  {project.title}
                </h1>
                <Badge tone="ocean">{project.project_type}</Badge>
                {project.overall_mood && <Badge tone="cyan">{project.overall_mood}</Badge>}
              </div>
              {project.description && (
                <p className="max-w-3xl text-sm leading-relaxed text-ink-secondary">
                  {project.description}
                </p>
              )}
              <div className="flex flex-wrap gap-2 pt-1 text-xs">
                <Badge tone="slate">{scenes.length} scenes</Badge>
                <Badge tone="ocean">{analyzedCount} analyzed</Badge>
                <Badge tone="emerald">{totalGeneratedAudios} audios generated</Badge>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {scenes.length >= 2 && (
                <Button
                  variant="cyan"
                  loading={planningContinuity}
                  onClick={handleGenerateContinuityPlan}
                >
                  <GitMerge className="h-4 w-4" />
                  {continuityPlan ? 'Refresh Continuity Plan' : 'Generate Continuity Plan'}
                </Button>
              )}
              <Button onClick={openAddModal}>
                <Plus className="h-4 w-4" />
                Add Scene
              </Button>
            </div>
          </div>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError('')} />

      {scenes.length > 0 && <SceneMoodArc scenes={scenes} />}

      {project && scenes.length > 0 && (
        <SoundtrackBuilderCard
          project={project}
          scenes={scenes}
          continuityPlan={continuityPlan}
          soundtrackSettings={project.soundtrack_settings}
          onSaveSettings={handleSaveSoundtrackSettings}
          savingSettings={savingSettings}
          onGenerateSoundtrack={handleGenerateSoundtrack}
          generating={generatingSoundtrack}
        />
      )}

      {continuityPlan && (
        <div className="ocean-card space-y-2.5 border-ocean-200 p-5 dark:border-ocean-400/25">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-ocean-200 bg-ocean-soft text-ocean-accent dark:border-ocean-400/30 dark:bg-ocean-500/15">
                <GitMerge className="h-4 w-4" />
              </span>
              <h3 className="text-sm font-semibold text-ink-primary">
                Scene-to-Scene Continuity Plan
              </h3>
            </div>
            <Badge tone={continuityPlan.source === 'groq' ? 'emerald' : 'slate'}>
              {continuityPlan.source === 'groq'
                ? `Groq AI (${continuityPlan.model_used || 'LLM'})`
                : 'Local Fallback'}
            </Badge>
          </div>
          <p className="text-xs leading-relaxed text-ink-secondary">
            {continuityPlan.overall_arc_summary}
          </p>
        </div>
      )}

      {scenes.length === 0 ? (
        <EmptyState
          title="No scenes added yet"
          description="Add your opening scene and build out your story sequence for continuity-aware scoring."
          action={
            <Button onClick={openAddModal}>
              <Plus className="h-4 w-4" /> Add First Scene
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {scenes.map((scene, index) => {
            const nextScene = scenes[index + 1];
            const transition = nextScene
              ? transitionsByPair[`${scene.id}:${nextScene.id}`]
              : null;
            return (
              <Fragment key={scene.id}>
                <SceneEditorCard
                  scene={scene}
                  index={index}
                  totalScenes={scenes.length}
                  onSuggest={handleSuggest}
                  suggestingId={suggestingId}
                  onGenerateConceptAudio={handleGenerateConceptAudio}
                  onGenerateAllAudios={handleGenerateAllAudios}
                  onSelectTrack={handleSelectConceptTrack}
                  selectingTrackId={selectingTrackId}
                  activeConceptJobs={activeConceptJobs}
                  batchState={batchStates[scene.id]}
                  onEdit={openEditModal}
                  onMove={handleMoveScene}
                  onDelete={handleDeleteScene}
                />
                {transition && <SceneTransitionConnector transition={transition} />}
              </Fragment>
            );
          })}
        </div>
      )}

      <Modal
        open={modalOpen}
        title={editingScene ? `Edit Scene ${editingScene.order_index}` : 'Add Scene to Storyboard'}
        onClose={() => {
          setModalOpen(false);
          setEditingScene(null);
        }}
      >
        <form onSubmit={handleSaveScene} className="space-y-4">
          <div>
            <label className="ocean-label" htmlFor="new-scene-title">
              Scene Title *
            </label>
            <input
              id="new-scene-title"
              className="ocean-input"
              placeholder="e.g., Rainy Alleyway Intro"
              value={sceneForm.title}
              onChange={(e) => setSceneForm({ ...sceneForm, title: e.target.value })}
              required
            />
          </div>
          <div>
            <label className="ocean-label" htmlFor="new-scene-desc">
              Scene Description *
            </label>
            <textarea
              id="new-scene-desc"
              rows={3}
              minLength={8}
              className="ocean-input resize-y"
              placeholder="What happens visually and emotionally in this scene?"
              value={sceneForm.description}
              onChange={(e) => setSceneForm({ ...sceneForm, description: e.target.value })}
              required
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="ocean-label" htmlFor="new-scene-dur">
                Target Duration
              </label>
              <select
                id="new-scene-dur"
                className="ocean-input"
                value={sceneForm.target_duration_sec}
                onChange={(e) =>
                  setSceneForm({ ...sceneForm, target_duration_sec: Number(e.target.value) })
                }
              >
                {DURATION_OPTIONS.map((sec) => (
                  <option key={sec} value={sec} className="bg-surface-card text-ink-primary">
                    {sec} seconds
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="ocean-label" htmlFor="new-scene-mood">
                Mood Hint
              </label>
              <input
                id="new-scene-mood"
                className="ocean-input"
                placeholder="e.g., tense, reflective"
                value={sceneForm.desired_mood_hint}
                onChange={(e) => setSceneForm({ ...sceneForm, desired_mood_hint: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="ocean-label" htmlFor="new-scene-trans">
              Transition Note (Optional)
            </label>
            <input
              id="new-scene-trans"
              className="ocean-input"
              placeholder="e.g., Build energy smoothly into the rooftop chase"
              value={sceneForm.transition_note}
              onChange={(e) => setSceneForm({ ...sceneForm, transition_note: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 border-t border-line-subtle pt-3">
            <Button
              variant="secondary"
              onClick={() => {
                setModalOpen(false);
                setEditingScene(null);
              }}
            >
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editingScene ? 'Save Changes' : 'Save Scene'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
