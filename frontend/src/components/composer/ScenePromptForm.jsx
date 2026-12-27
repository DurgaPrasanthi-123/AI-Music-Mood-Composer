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
    <form onSubmit={handleSubmit} className="ocean-card space-y-5 p-5 sm:p-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="space-y-1">
          <h2 className="text-lg font-semibold text-ink-primary">{labels.formHeading}</h2>
          <p className="text-xs leading-relaxed text-ink-secondary">{labels.formSubheading}</p>
        </div>

        {/* Global Language Selector + Input Method Tabs */}
        <div className="flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center lg:justify-end">
          <div className="inline-flex w-fit items-center gap-1.5 rounded-xl border border-line-subtle bg-surface-input px-3 py-2 shadow-sm transition-colors duration-200 focus-within:border-ocean-500 focus-within:ring-2 focus-within:ring-ocean-500/20">
            <Globe className="h-3.5 w-3.5 shrink-0 text-ocean-accent" aria-hidden="true" />
            <label htmlFor="global-language" className="sr-only">
              {labels.languageLabel}
            </label>
            <select
              id="global-language"
              value={currentLang}
              onChange={(e) => onChange({ ...values, language: e.target.value })}
              className="bg-transparent text-xs font-medium text-ink-primary focus:outline-none"
            >
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option
                  key={lang.code}
                  value={lang.code}
                  className="bg-surface-card text-ink-primary"
                >
                  {lang.nativeLabel}
                </option>
              ))}
            </select>
          </div>

          <div
            className="flex max-w-full flex-wrap gap-1 rounded-2xl border border-line-subtle bg-surface-card-alt p-1.5 text-xs font-medium sm:inline-flex sm:flex-nowrap sm:overflow-x-auto"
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
                  className={`inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl px-3 py-2 transition-all duration-200 ${
                    active
                      ? 'bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:from-ocean-500 dark:to-sky-500'
                      : 'text-ink-secondary hover:bg-surface-card hover:text-ink-primary'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" />
                  <span>{label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {currentLang !== 'en' && (
        <p className="rounded-xl border border-ocean-200 bg-ocean-soft/60 px-3.5 py-2 text-[11px] font-medium text-ocean-800 dark:border-ocean-400/25 dark:bg-ocean-500/10 dark:text-ocean-200">
          {labels.englishPromptNote}
        </p>
      )}

      {/* Tab-Specific Input Panels */}
      {activeTab === 'text' && (
        <div className="space-y-2">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
            Quick Scene Presets
          </p>
          <div className="flex flex-wrap gap-2">
            {QUICK_PRESETS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => applyPreset(preset)}
                className="rounded-full border border-line-subtle bg-surface-card-alt px-3.5 py-1.5 text-xs font-medium text-ink-secondary transition-all duration-200 hover:-translate-y-0.5 hover:border-ocean-400/60 hover:bg-ocean-soft/70 hover:text-ocean-800 dark:hover:text-ocean-100"
              >
                {preset.label}
              </button>
            ))}
          </div>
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
        <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-line-subtle bg-surface-card-alt/70 px-3 py-2 text-xs">
          <span className="font-medium text-ink-muted">Active hints:</span>
          {values.input_source && values.input_source !== 'text' && (
            <Badge tone="ocean">Source: {values.input_source}</Badge>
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
            className="ml-1 text-[11px] font-medium text-ocean-accent underline decoration-ocean-400/50 underline-offset-2 transition hover:text-ocean-700 dark:hover:text-ocean-300"
          >
            Clear hints
          </button>
        </div>
      )}

      {/* Shared Editable Fields */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className="ocean-label" htmlFor="scene-title">
            {labels.sceneTitleLabel}
          </label>
          <input
            id="scene-title"
            className="ocean-input"
            placeholder="e.g., Rainy Alleyway Opening"
            value={values.scene_title}
            onChange={(e) => onChange({ ...values, scene_title: e.target.value })}
          />
        </div>
        <div>
          <label className="ocean-label" htmlFor="mood-hint">
            {labels.moodHintLabel}
          </label>
          <input
            id="mood-hint"
            className="ocean-input"
            placeholder="e.g., mysterious, bittersweet, uplifting"
            value={values.desired_mood_hint}
            onChange={(e) => onChange({ ...values, desired_mood_hint: e.target.value })}
          />
        </div>
      </div>

      <div>
        <label className="ocean-label" htmlFor="scene-description">
          {labels.descriptionLabel}
        </label>
        <textarea
          id="scene-description"
          rows={4}
          required
          minLength={8}
          className="ocean-input resize-y leading-relaxed"
          placeholder="Example: A lone traveler steps into a misty pine forest at dawn after leaving everything behind, feeling both grief and quiet hope..."
          value={values.description}
          onChange={(e) => onChange({ ...values, description: e.target.value })}
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label className="ocean-label" htmlFor="num-concepts">
            Alternative Concepts
          </label>
          <select
            id="num-concepts"
            className="ocean-input"
            value={values.num_concepts}
            onChange={(e) => onChange({ ...values, num_concepts: Number(e.target.value) })}
          >
            <option value={2} className="bg-surface-card text-ink-primary">
              2 concepts
            </option>
            <option value={3} className="bg-surface-card text-ink-primary">
              3 concepts
            </option>
            <option value={4} className="bg-surface-card text-ink-primary">
              4 concepts
            </option>
          </select>
        </div>
        <div>
          <label className="ocean-label" htmlFor="duration-sec">
            Target Duration
          </label>
          <select
            id="duration-sec"
            className="ocean-input"
            value={values.duration_sec}
            onChange={(e) => onChange({ ...values, duration_sec: Number(e.target.value) })}
          >
            {DURATION_OPTIONS.map((sec) => (
              <option key={sec} value={sec} className="bg-surface-card text-ink-primary">
                {sec} seconds
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="ocean-label" htmlFor="vocal-mode">
            Vocal Mode
          </label>
          <select
            id="vocal-mode"
            className="ocean-input"
            value={values.vocal_mode}
            onChange={(e) => onChange({ ...values, vocal_mode: e.target.value })}
          >
            <option value="instrumental" className="bg-surface-card text-ink-primary">
              Instrumental
            </option>
            <option value="hybrid" className="bg-surface-card text-ink-primary">
              Hybrid / Wordless Choir
            </option>
            <option value="vocal" className="bg-surface-card text-ink-primary">
              With Vocals
            </option>
          </select>
        </div>
        <div>
          <label className="ocean-label" htmlFor="pref-genre">
            Preferred Genre
          </label>
          <input
            id="pref-genre"
            className="ocean-input"
            placeholder="Optional (e.g., Lo-Fi)"
            value={values.preferred_genre}
            onChange={(e) => onChange({ ...values, preferred_genre: e.target.value })}
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line-subtle pt-4">
        <p className="text-xs text-ink-muted">
          Analyzed via Groq LLM grounded with FAISS music-theory RAG.
        </p>
        <Button type="submit" size="lg" loading={loading} className="w-full sm:w-auto">
          <Sparkles className="h-4 w-4" />
          {labels.submitButton}
        </Button>
      </div>
    </form>
  );
}
