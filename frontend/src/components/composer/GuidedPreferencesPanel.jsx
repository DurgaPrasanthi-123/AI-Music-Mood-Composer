import { useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import {
  buildGuidedDescription,
  DURATION_OPTIONS,
  GENRE_OPTIONS,
  INSTRUMENT_OPTIONS,
  intensityLabel,
  TEMPO_BANDS,
} from '../../utils/promptBuilders';
import { getComposerLabels } from '../../utils/languages';
import Badge from '../common/Badge';
import Button from '../common/Button';

export default function GuidedPreferencesPanel({ values, onChange }) {
  const labels = getComposerLabels(values.language || 'en');
  const [genre, setGenre] = useState(values.preferred_genre || '');
  const [instruments, setInstruments] = useState(values.preferred_instruments || []);
  const [tempoBpm, setTempoBpm] = useState(values.preferred_tempo_bpm ?? 100);
  const [intensity, setIntensity] = useState(values.preferred_intensity ?? 5);
  const [durationSec, setDurationSec] = useState(values.duration_sec || 30);
  const [customNote, setCustomNote] = useState('');

  const toggleInstrument = (inst) => {
    setInstruments((prev) =>
      prev.includes(inst) ? prev.filter((x) => x !== inst) : [...prev, inst]
    );
  };

  const handleApply = () => {
    const description = buildGuidedDescription({
      genre,
      instruments,
      tempoBpm,
      intensity,
      durationSec,
      customNote,
    });
    onChange({
      ...values,
      description,
      preferred_genre: genre,
      preferred_instruments: instruments,
      preferred_tempo_bpm: tempoBpm,
      preferred_intensity: intensity,
      duration_sec: durationSec,
      input_source: 'guided',
    });
  };

  return (
    <div className="space-y-5 rounded-2xl border border-line-subtle bg-surface-card-alt/75 p-4 transition-colors duration-200 sm:p-5">
      {/* Genres */}
      <div className="space-y-2">
        <label className="ocean-label mb-0">{labels.genreLabel}</label>
        <div className="flex flex-wrap gap-2">
          {GENRE_OPTIONS.map((g) => {
            const active = genre === g;
            return (
              <button
                key={g}
                type="button"
                aria-pressed={active}
                onClick={() => setGenre((prev) => (prev === g ? '' : g))}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                  active
                    ? 'border-ocean-500 bg-gradient-to-r from-ocean-600 to-ocean-500 text-white shadow-ocean dark:border-ocean-300/40 dark:from-ocean-500 dark:to-sky-500'
                    : 'border-line-subtle bg-surface-card text-ink-secondary hover:border-ocean-400/60 hover:bg-ocean-soft/50 hover:text-ink-primary'
                }`}
              >
                {g}
              </button>
            );
          })}
        </div>
      </div>

      {/* Instruments */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <label className="ocean-label mb-0">{labels.instrumentsLabel}</label>
          {instruments.length > 0 && (
            <Badge tone="emerald">{instruments.length} selected</Badge>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {INSTRUMENT_OPTIONS.map((inst) => {
            const active = instruments.includes(inst);
            return (
              <button
                key={inst}
                type="button"
                aria-pressed={active}
                onClick={() => toggleInstrument(inst)}
                className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-200 ${
                  active
                    ? 'border-emerald-400 bg-emerald-50 text-emerald-800 shadow-sm dark:border-emerald-400/60 dark:bg-emerald-500/20 dark:text-emerald-100'
                    : 'border-line-subtle bg-surface-card text-ink-secondary hover:border-emerald-400/50 hover:text-ink-primary'
                }`}
              >
                {inst}
              </button>
            );
          })}
        </div>
      </div>

      {/* Tempo Bands + Exact BPM */}
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="ocean-label mb-0" htmlFor="guided-tempo">
            {labels.tempoLabel}
          </label>
          <span className="rounded-full bg-surface-card px-2.5 py-0.5 font-mono text-xs font-semibold text-ocean-accent ring-1 ring-line-subtle">
            {tempoBpm} BPM
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {TEMPO_BANDS.map((band) => (
            <button
              key={band.id}
              type="button"
              onClick={() => setTempoBpm(band.defaultBpm)}
              className="rounded-xl border border-line-subtle bg-surface-card px-2.5 py-1.5 text-[11px] text-ink-secondary transition hover:border-ocean-400/60 hover:bg-ocean-soft/50 hover:text-ink-primary"
            >
              <strong className="text-ink-primary">{band.label}:</strong> {band.range}
            </button>
          ))}
        </div>
        <input
          id="guided-tempo"
          type="range"
          min={40}
          max={180}
          step={1}
          value={tempoBpm}
          onChange={(e) => setTempoBpm(Number(e.target.value))}
          className="ocean-slider w-full"
        />
      </div>

      {/* Intensity & Duration */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs">
            <label className="ocean-label mb-0" htmlFor="guided-intensity">
              Intensity
            </label>
            <span className="rounded-full bg-surface-card px-2.5 py-0.5 font-semibold text-ocean-accent ring-1 ring-line-subtle">
              {intensity}/10 ({intensityLabel(intensity)})
            </span>
          </div>
          <input
            id="guided-intensity"
            type="range"
            min={1}
            max={10}
            step={1}
            value={intensity}
            onChange={(e) => setIntensity(Number(e.target.value))}
            className="ocean-slider w-full"
          />
        </div>
        <div>
          <label className="ocean-label" htmlFor="guided-duration">
            Target Duration
          </label>
          <select
            id="guided-duration"
            className="ocean-input"
            value={durationSec}
            onChange={(e) => setDurationSec(Number(e.target.value))}
          >
            {DURATION_OPTIONS.map((sec) => (
              <option key={sec} value={sec} className="bg-surface-card text-ink-primary">
                {sec} seconds
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Optional context note */}
      <div>
        <label className="ocean-label" htmlFor="guided-note">
          Optional Scene Note (to combine with preferences)
        </label>
        <input
          id="guided-note"
          className="ocean-input"
          placeholder="e.g., Opening scene of a quiet coastal documentary..."
          value={customNote}
          onChange={(e) => setCustomNote(e.target.value)}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line-subtle pt-3">
        <p className="text-[11px] text-ink-muted">
          Populates the shared description and musical preference fields for review.
        </p>
        <Button variant="cyan" size="sm" onClick={handleApply}>
          <SlidersHorizontal className="h-3.5 w-3.5" />
          {labels.applyGuidedButton}
        </Button>
      </div>
    </div>
  );
}
