import { useState } from 'react';
import {
  Check,
  Clock,
  CloudRain,
  Eye,
  Feather,
  Flame,
  Heart,
  Moon,
  Music,
  Shield,
  Sparkles,
  Sun,
  Sunrise,
  Timer,
  Wand2,
  Waves,
  Zap,
} from 'lucide-react';
import {
  buildMoodDescription,
  intensityLabel,
  MOOD_OPTIONS,
  SETTING_OPTIONS,
} from '../../utils/promptBuilders';
import { getComposerLabels } from '../../utils/languages';
import Badge from '../common/Badge';
import Button from '../common/Button';

const MOOD_ICONS = {
  Calm: Waves,
  Hopeful: Sunrise,
  Joyful: Sun,
  Romantic: Heart,
  Nostalgic: Clock,
  Mysterious: Eye,
  Melancholic: CloudRain,
  Suspenseful: Timer,
  Tense: Zap,
  Heroic: Shield,
  Epic: Flame,
  Eerie: Moon,
  Peaceful: Feather,
  Playful: Music,
  Dreamy: Sparkles,
};

export default function MoodSelectorPanel({ values, onChange }) {
  const labels = getComposerLabels(values.language || 'en');
  const [selectedMoods, setSelectedMoods] = useState([]);
  const [selectedSetting, setSelectedSetting] = useState('');
  const [intensity, setIntensity] = useState(values.preferred_intensity ?? 5);

  const toggleMood = (mood) => {
    setSelectedMoods((prev) => {
      if (prev.includes(mood)) return prev.filter((m) => m !== mood);
      if (prev.length >= 3) return prev; // Max 3 moods
      return [...prev, mood];
    });
  };

  const handleApply = () => {
    if (selectedMoods.length === 0 && !selectedSetting) return;
    const description = buildMoodDescription({
      moods: selectedMoods,
      setting: selectedSetting,
      intensity,
    });
    onChange({
      ...values,
      scene_title: selectedSetting || selectedMoods.join(' & ') || values.scene_title,
      desired_mood_hint: selectedMoods.map((m) => m.toLowerCase()).join(', '),
      description,
      preferred_intensity: intensity,
      input_source: 'mood',
    });
  };

  return (
    <div className="space-y-5 rounded-2xl border border-line-subtle bg-surface-card-alt/75 p-4 transition-colors duration-200 sm:p-5">
      {/* Mood Chips */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <label className="ocean-label mb-0">{labels.moodSelectLabel}</label>
          <Badge tone={selectedMoods.length >= 3 ? 'amber' : 'ocean'}>
            {selectedMoods.length}/3 selected
          </Badge>
        </div>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5">
          {MOOD_OPTIONS.map((mood) => {
            const active = selectedMoods.includes(mood);
            const disabled = !active && selectedMoods.length >= 3;
            const MoodIcon = MOOD_ICONS[mood] || Sparkles;
            return (
              <button
                key={mood}
                type="button"
                disabled={disabled}
                aria-pressed={active}
                onClick={() => toggleMood(mood)}
                className={`group flex items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-left text-xs font-medium transition-all duration-200 active:scale-[0.98] ${
                  active
                    ? 'border-ocean-500 bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:border-ocean-300/40 dark:from-ocean-500 dark:to-sky-500'
                    : 'border-line-subtle bg-surface-card text-ink-secondary hover:-translate-y-0.5 hover:border-ocean-400/60 hover:bg-ocean-soft/50 hover:text-ink-primary disabled:cursor-not-allowed disabled:opacity-45 disabled:hover:translate-y-0'
                }`}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <MoodIcon
                    className={`h-3.5 w-3.5 shrink-0 transition-colors ${
                      active ? 'text-white' : 'text-ocean-accent'
                    }`}
                  />
                  <span className="truncate">{mood}</span>
                </span>
                {active && <Check className="h-3.5 w-3.5 shrink-0 text-white" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* Scene Setting Chips */}
      <div className="space-y-2">
        <label className="ocean-label mb-0">{labels.settingLabel}</label>
        <div className="flex flex-wrap gap-2">
          {SETTING_OPTIONS.map(({ label }) => {
            const active = selectedSetting === label;
            return (
              <button
                key={label}
                type="button"
                aria-pressed={active}
                onClick={() => setSelectedSetting((prev) => (prev === label ? '' : label))}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                  active
                    ? 'border-ocean-500 bg-ocean-soft text-ocean-800 shadow-sm dark:border-ocean-400/60 dark:bg-ocean-500/20 dark:text-ocean-100'
                    : 'border-line-subtle bg-surface-card text-ink-secondary hover:border-ocean-400/50 hover:text-ink-primary'
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Intensity Slider */}
      <div className="space-y-2">
        <div className="flex items-center justify-between text-xs">
          <label className="ocean-label mb-0" htmlFor="mood-intensity">
            {labels.intensityLabel}
          </label>
          <span className="rounded-full bg-surface-card px-2.5 py-0.5 font-semibold text-ocean-accent ring-1 ring-line-subtle">
            {intensity}/10 ({intensityLabel(intensity)})
          </span>
        </div>
        <input
          id="mood-intensity"
          type="range"
          min={1}
          max={10}
          step={1}
          value={intensity}
          onChange={(e) => setIntensity(Number(e.target.value))}
          className="ocean-slider w-full"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-subtle pt-3">
        <p className="text-[11px] text-ink-muted">
          Generates an editable scene description below — nothing is submitted automatically.
        </p>
        <Button
          variant="cyan"
          size="sm"
          disabled={selectedMoods.length === 0 && !selectedSetting}
          onClick={handleApply}
        >
          <Wand2 className="h-3.5 w-3.5" />
          {labels.applyMoodButton}
        </Button>
      </div>
    </div>
  );
}
