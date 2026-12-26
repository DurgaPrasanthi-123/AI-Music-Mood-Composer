import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { CheckCircle2 } from 'lucide-react';
import { audioApi } from '../api/audioApi';
import { libraryApi } from '../api/libraryApi';
import { useAudioPlayer } from '../context/AudioPlayerContext';
import { useAuth } from '../context/AuthContext';
import { useAudioPolling } from '../hooks/useAudioPolling';
import { useComposition } from '../hooks/useComposition';
import ErrorBanner from '../components/common/ErrorBanner';
import Loader from '../components/common/Loader';
import ConceptComparison from '../components/composer/ConceptComparison';
import EmotionBreakdown from '../components/composer/EmotionBreakdown';
import MetadataPanel from '../components/composer/MetadataPanel';
import MusicalParamsPanel from '../components/composer/MusicalParamsPanel';
import PromptEditorBox from '../components/composer/PromptEditorBox';
import ScenePromptForm from '../components/composer/ScenePromptForm';

export default function ComposerPage() {
  const [searchParams] = useSearchParams();
  const compositionIdParam = searchParams.get('compositionId');

  const {
    composition,
    activeConcept,
    activeConceptId,
    setActiveConceptId,
    loading,
    refining,
    error,
    setError,
    analyze,
    loadById,
    regenerate,
    refine,
  } = useComposition();

  const { playTrack } = useAudioPlayer();
  const { health } = useAuth();
  const [successMsg, setSuccessMsg] = useState('');
  const [genError, setGenError] = useState('');

  const [formValues, setFormValues] = useState({
    scene_title: '',
    desired_mood_hint: '',
    description: '',
    input_source: 'text',
    language: 'en',
    num_concepts: 3,
    duration_sec: 30,
    vocal_mode: 'instrumental',
    preferred_genre: '',
    preferred_instruments: [],
    preferred_tempo_bpm: null,
    preferred_intensity: null,
  });

  const handleJobCompleted = useCallback(
    async (completedJob) => {
      if (!completedJob.track_id) return;
      try {
        const track = await libraryApi.getTrack(completedJob.track_id);
        setSuccessMsg(`Generated "${track.title}" and saved it to your Music Library.`);
        playTrack(track);
      } catch {
        setSuccessMsg('Audio generated and saved to your Library.');
      }
    },
    [playTrack]
  );

  const { job, isPolling, pollError, startPolling } = useAudioPolling(handleJobCompleted);

  useEffect(() => {
    if (compositionIdParam) {
      loadById(compositionIdParam)
        .then((data) => {
          setFormValues((prev) => ({
            ...prev,
            scene_title: data.scene_title || '',
            description: data.input_text || '',
            language: data.language || 'en',
            duration_sec: data.input_preferences?.duration_sec || 30,
            vocal_mode: data.input_preferences?.vocal_mode || 'instrumental',
            preferred_genre: data.input_preferences?.preferred_genre || '',
            preferred_instruments: data.input_preferences?.preferred_instruments || [],
            preferred_tempo_bpm: data.input_preferences?.preferred_tempo_bpm ?? null,
            preferred_intensity: data.input_preferences?.preferred_intensity ?? null,
          }));
        })
        .catch(() => {});
    }
  }, [compositionIdParam, loadById]);

  const handleAnalyze = async () => {
    setSuccessMsg('');
    await analyze({
      description: formValues.description,
      scene_title: formValues.scene_title || null,
      desired_mood_hint: formValues.desired_mood_hint || null,
      input_source: formValues.input_source || 'text',
      language: formValues.language || 'en',
      preferences: {
        num_concepts: formValues.num_concepts,
        duration_sec: formValues.duration_sec,
        vocal_mode: formValues.vocal_mode,
        preferred_genre: formValues.preferred_genre || null,
        preferred_instruments:
          formValues.preferred_instruments?.length > 0 ? formValues.preferred_instruments : null,
        preferred_tempo_bpm: formValues.preferred_tempo_bpm ?? null,
        preferred_intensity: formValues.preferred_intensity ?? null,
      },
    });
  };

  const handleGenerateAudio = async ({ conceptId, promptOverride, durationSec, title }) => {
    if (!composition) return;
    setGenError('');
    setSuccessMsg('');
    try {
      const initialJob = await audioApi.generate({
        composition_id: composition.id,
        concept_id: conceptId,
        prompt_override: promptOverride,
        duration_sec: durationSec,
        title,
      });
      startPolling(initialJob);
    } catch (err) {
      setGenError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">AI Music Mood &amp; Scene Composer</h1>
        <p className="mt-1 text-sm text-slate-400">
          Analyze scenes, detect emotions, compare alternative musical concepts, refine prompts, and generate audio.
        </p>
      </div>

      <ErrorBanner message={error || genError || pollError} onDismiss={() => { setError(''); setGenError(''); }} />

      {successMsg && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          {successMsg}
        </div>
      )}

      <ScenePromptForm
        values={formValues}
        onChange={setFormValues}
        onSubmit={handleAnalyze}
        loading={loading}
      />

      {loading && !composition && (
        <Loader label="Retrieving RAG music theory & analyzing mood with Groq AI..." />
      )}

      {composition && (
        <div className="space-y-6">
          <EmotionBreakdown
            emotions={composition.emotions}
            ragRefs={composition.rag_context_refs}
          />

          <ConceptComparison
            concepts={composition.concepts}
            activeConceptId={activeConceptId}
            onSelect={setActiveConceptId}
            onRegenerate={() =>
              regenerate({
                num_concepts: formValues.num_concepts,
                direction_note: 'Propose fresh, contrasting genres and textures.',
              })
            }
            loading={loading}
          />

          {activeConcept && (
            <>
              <MusicalParamsPanel concept={activeConcept} />
              <PromptEditorBox
                concept={activeConcept}
                compositionId={composition.id}
                defaultDurationSec={composition.input_preferences?.duration_sec ?? formValues.duration_sec}
                audioProvider={health?.audio_provider}
                onRefine={refine}
                refining={refining}
                onGenerateAudio={handleGenerateAudio}
                generating={isPolling}
                job={job}
              />
            </>
          )}

          <MetadataPanel composition={composition} />
        </div>
      )}
    </div>
  );
}
