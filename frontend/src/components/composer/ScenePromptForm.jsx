import { useState } from 'react';
import { AlignLeft, Globe, ImagePlus, Mic, Palette, SlidersHorizontal, Sparkles } from 'lucide-react';
import { QUICK_PRESETS } from '../../utils/constants';
import { getComposerLabels, SUPPORTED_LANGUAGES } from '../../utils/languages';
import { DURATION_OPTIONS } from '../../utils/promptBuilders';
import Badge from '../common/Badge';
import Button from '../common/Button';
import GuidedPreferencesPanel from './GuidedPreferencesPanel';
import ImageUploadPanel from './ImageUploadPanel';
import MoodSelectorPanel from './MoodSelectorPanel';
import VoiceInputPanel from './VoiceInputPanel';

const INPUT_TABS = [
  { id: 'text', label: 'Text', icon: AlignLeft },
  { id: 'voice', label: 'Voice', icon: Mic },
  { id: 'mood', label: 'Mood Picker', icon: Palette },
  { id: 'guided', label: 'Guided Setup', icon: SlidersHorizontal },
  { id: 'image', label: 'Image', icon: ImagePlus },
];

export default function ScenePromptForm({ values, onChange, onSubmit, loading }) {
  const [activeTab, setActiveTab] = useState('text');
  const currentLang = values.language || 'en';
  const labels = getComposerLabels(currentLang);

  const applyPreset = (preset) => {
    onChange({
      ...values,
      scene_title: preset.label,
      desired_mood_hint: preset.mood,
      description: preset.description,
      input_source: 'text',
    });
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit();
  };

  return (
    <form onSubmit={handleSubmit} className="studio-card space-y-5 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-white">{labels.formHeading}</h2>
          <p className="text-xs text-slate-400">{labels.formSubheading}</p>
        </div>

        {/* Global Language Selector + Input Method Tabs */}
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex items-center gap-1.5 rounded-xl border border-studio-700 bg-studio-950 px-2.5 py-1.5">
            <Globe className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
            <label htmlFor="global-language" className="sr-only">
              {labels.languageLabel}
            </label>
            <select
              id="global-language"
              value={currentLang}
              onChange={(e) => onChange({ ...values, language: e.target.value })}
              className="bg-transparent text-xs font-medium text-slate-100 focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code} className="bg-studio-900 text-slate-100">
                  {lang.nativeLabel}
                </option>
              ))}
            </select>
          </div>

          <div
            className="inline-flex rounded-xl border border-studio-700 bg-studio-950 p-1 text-xs font-medium"
            role="tablist"
            aria-label="Input method"
          >
          {INPUT_TABS.map(({ id, label, icon: Icon }) => {
            const active = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveTab(id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 transition ${
                  active
                    ? 'bg-gradient-to-r from-indigo-500/30 to-violet-500/20 text-white shadow-sm'
                    : 'text-slate-400 hover:text-slate-100'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            );
          })}
          </div>
        </div>
      </div>

      {currentLang !== 'en' && (
        <p className="rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-3 py-1.5 text-[11px] text-cyan-200">
          {labels.englishPromptNote}
        </p>
      )}

      {/* Tab-Specific Input Panels */}
      {activeTab === 'text' && (
        <div className="flex flex-wrap gap-2">
          {QUICK_PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => applyPreset(preset)}
              className="rounded-full border border-studio-600/80 bg-studio-800/80 px-3 py-1 text-xs text-slate-300 transition hover:border-indigo-400/50 hover:bg-indigo-500/15 hover:text-white"
            >
              {preset.label}
            </button>
          ))}
        </div>
      )}

      {activeTab === 'voice' && <VoiceInputPanel values={values} onChange={onChange} />}

      {activeTab === 'mood' && <MoodSelectorPanel values={values} onChange={onChange} />}

      {activeTab === 'guided' && <GuidedPreferencesPanel values={values} onChange={onChange} />}

      {activeTab === 'image' && <ImageUploadPanel values={values} onChange={onChange} />}

      {/* Active Preference Summary Pills (if set via Mood Picker or Guided Setup) */}
      {(values.preferred_tempo_bpm != null ||
        values.preferred_intensity != null ||
        (values.preferred_instruments || []).length > 0) && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs">
          <span className="text-slate-400">Active hints:</span>
          {values.input_source && values.input_source !== 'text' && (
            <Badge tone="indigo">Source: {values.input_source}</Badge>
          )}
          {values.preferred_tempo_bpm != null && (
            <Badge tone="cyan">{values.preferred_tempo_bpm} BPM</Badge>
          )}
          {values.preferred_intensity != null && (
            <Badge tone="amber">Intensity {values.preferred_intensity}/10</Badge>
          )}
          {(values.preferred_instruments || []).slice(0, 4).map((inst) => (
            <Badge key={inst} tone="emerald">
              {inst}
            </Badge>
          ))}
          <button
            type="button"
            onClick={() =>
              onChange({
                ...values,
                preferred_instruments: [],
                preferred_tempo_bpm: null,
                preferred_intensity: null,
                input_source: 'text',
              })
            }
            className="ml-1 text-[11px] text-slate-400 underline hover:text-white"
          >
            Clear hints
          </button>
        </div>
      )}

      {/* Shared Editable Fields */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="studio-label" htmlFor="scene-title">
            {labels.sceneTitleLabel}
          </label>
          <input
            id="scene-title"
            className="studio-input"
            placeholder="e.g., Rainy Alleyway Opening"
            value={values.scene_title}
            onChange={(e) => onChange({ ...values, scene_title: e.target.value })}
          />
        </div>
        <div>
          <label className="studio-label" htmlFor="mood-hint">
            {labels.moodHintLabel}
          </label>
          <input
            id="mood-hint"
            className="studio-input"
            placeholder="e.g., mysterious, bittersweet, uplifting"
            value={values.desired_mood_hint}
            onChange={(e) => onChange({ ...values, desired_mood_hint: e.target.value })}
          />
        </div>
      </div>

      <div>
        <label className="studio-label" htmlFor="scene-description">
          {labels.descriptionLabel}
        </label>
        <textarea
          id="scene-description"
          rows={4}
          required
          minLength={8}
          className="studio-input resize-y"
          placeholder="Example: A lone traveler steps into a misty pine forest at dawn after leaving everything behind, feeling both grief and quiet hope..."
          value={values.description}
          onChange={(e) => onChange({ ...values, description: e.target.value })}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-4">
        <div>
          <label className="studio-label" htmlFor="num-concepts">
            Alternative Concepts
          </label>
          <select
            id="num-concepts"
            className="studio-input"
            value={values.num_concepts}
            onChange={(e) => onChange({ ...values, num_concepts: Number(e.target.value) })}
          >
            <option value={2}>2 concepts</option>
            <option value={3}>3 concepts</option>
            <option value={4}>4 concepts</option>
          </select>
        </div>
        <div>
          <label className="studio-label" htmlFor="duration-sec">
            Target Duration
          </label>
          <select
            id="duration-sec"
            className="studio-input"
            value={values.duration_sec}
            onChange={(e) => onChange({ ...values, duration_sec: Number(e.target.value) })}
          >
            {DURATION_OPTIONS.map((sec) => (
              <option key={sec} value={sec}>
                {sec} seconds
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="studio-label" htmlFor="vocal-mode">
            Vocal Mode
          </label>
          <select
            id="vocal-mode"
            className="studio-input"
            value={values.vocal_mode}
            onChange={(e) => onChange({ ...values, vocal_mode: e.target.value })}
          >
            <option value="instrumental">Instrumental</option>
            <option value="hybrid">Hybrid / Wordless Choir</option>
            <option value="vocal">With Vocals</option>
          </select>
        </div>
        <div>
          <label className="studio-label" htmlFor="pref-genre">
            Preferred Genre
          </label>
          <input
            id="pref-genre"
            className="studio-input"
            placeholder="Optional (e.g., Lo-Fi)"
            value={values.preferred_genre}
            onChange={(e) => onChange({ ...values, preferred_genre: e.target.value })}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <p className="text-xs text-slate-400">
          Analyzed via Groq LLM grounded with FAISS music-theory RAG.
        </p>
        <Button type="submit" size="lg" loading={loading}>
          <Sparkles className="h-4 w-4" />
          {labels.submitButton}
        </Button>
      </div>
    </form>
  );
}
