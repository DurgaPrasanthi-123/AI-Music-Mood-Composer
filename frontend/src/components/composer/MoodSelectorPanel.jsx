import { useState } from 'react';
import { Wand2 } from 'lucide-react';
import {
  buildMoodDescription,
  intensityLabel,
  MOOD_OPTIONS,
  SETTING_OPTIONS,
} from '../../utils/promptBuilders';
import { getComposerLabels } from '../../utils/languages';
import Badge from '../common/Badge';
import Button from '../common/Button';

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
    <div className="space-y-5 rounded-xl border border-studio-700/80 bg-studio-950/60 p-4">
      {/* Mood Chips */}
      <div className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <label className="studio-label mb-0">{labels.moodSelectLabel}</label>
          <Badge tone={selectedMoods.length >= 3 ? 'amber' : 'indigo'}>
            {selectedMoods.length}/3 selected
          </Badge>
        </div>
        <div className="flex flex-wrap gap-2">
          {MOOD_OPTIONS.map((mood) => {
            const active = selectedMoods.includes(mood);
            const disabled = !active && selectedMoods.length >= 3;
            return (
              <button
                key={mood}
                type="button"
                disabled={disabled}
                onClick={() => toggleMood(mood)}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-indigo-400 bg-indigo-500/25 text-white shadow-sm'
                    : 'border-studio-600/80 bg-studio-800/80 text-slate-300 hover:border-indigo-400/50 hover:text-white disabled:cursor-not-allowed disabled:opacity-40'
                }`}
              >
                {mood}
              </button>
            );
          })}
        </div>
      </div>

      {/* Scene Setting Chips */}
      <div className="space-y-2">
        <label className="studio-label mb-0">{labels.settingLabel}</label>
        <div className="flex flex-wrap gap-2">
          {SETTING_OPTIONS.map(({ label }) => {
            const active = selectedSetting === label;
            return (
              <button
                key={label}
                type="button"
                onClick={() => setSelectedSetting((prev) => (prev === label ? '' : label))}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-cyan-400 bg-cyan-500/20 text-cyan-100'
                    : 'border-studio-700 bg-studio-900 text-slate-300 hover:border-cyan-400/40 hover:text-white'
                }`}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Intensity Slider */}
      <div className="space-y-1.5">
        <div className="flex items-center justify-between text-xs">
          <label className="studio-label mb-0" htmlFor="mood-intensity">
            {labels.intensityLabel}
          </label>
          <span className="font-semibold text-amber-300">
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
          className="h-2 w-full cursor-pointer appearance-none rounded-full bg-studio-700 accent-amber-400"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <p className="text-[11px] text-slate-400">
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
