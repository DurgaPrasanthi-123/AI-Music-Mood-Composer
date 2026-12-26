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
    <div className="space-y-5 rounded-xl border border-studio-700/80 bg-studio-950/60 p-4">
      {/* Genres */}
      <div className="space-y-2">
        <label className="studio-label mb-0">{labels.genreLabel}</label>
        <div className="flex flex-wrap gap-2">
          {GENRE_OPTIONS.map((g) => {
            const active = genre === g;
            return (
              <button
                key={g}
                type="button"
                onClick={() => setGenre((prev) => (prev === g ? '' : g))}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-violet-400 bg-violet-500/25 text-white'
                    : 'border-studio-600/80 bg-studio-800/80 text-slate-300 hover:border-violet-400/50 hover:text-white'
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
          <label className="studio-label mb-0">{labels.instrumentsLabel}</label>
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
                onClick={() => toggleInstrument(inst)}
                className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? 'border-emerald-400 bg-emerald-500/20 text-emerald-100'
                    : 'border-studio-700 bg-studio-900 text-slate-300 hover:border-emerald-400/40 hover:text-white'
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
          <label className="studio-label mb-0" htmlFor="guided-tempo">
            {labels.tempoLabel}
          </label>
          <span className="font-mono text-xs font-semibold text-cyan-300">{tempoBpm} BPM</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {TEMPO_BANDS.map((band) => (
            <button
              key={band.id}
              type="button"
              onClick={() => setTempoBpm(band.defaultBpm)}
              className="rounded-lg border border-studio-600 bg-studio-800/80 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-cyan-400/50 hover:text-white"
            >
              <strong>{band.label}:</strong> {band.range}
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
          className="h-2 w-full cursor-pointer appearance-none rounded-full bg-studio-700 accent-cyan-400"
        />
      </div>

      {/* Intensity & Duration */}
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <label className="studio-label mb-0" htmlFor="guided-intensity">
              Intensity
            </label>
            <span className="font-semibold text-amber-300">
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
            className="h-2 w-full cursor-pointer appearance-none rounded-full bg-studio-700 accent-amber-400"
          />
        </div>
        <div>
          <label className="studio-label" htmlFor="guided-duration">
            Target Duration
          </label>
          <select
            id="guided-duration"
            className="studio-input"
            value={durationSec}
            onChange={(e) => setDurationSec(Number(e.target.value))}
          >
            {DURATION_OPTIONS.map((sec) => (
              <option key={sec} value={sec}>
                {sec} seconds
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Optional context note */}
      <div>
        <label className="studio-label" htmlFor="guided-note">
          Optional Scene Note (to combine with preferences)
        </label>
        <input
          id="guided-note"
          className="studio-input"
          placeholder="e.g., Opening scene of a quiet coastal documentary..."
          value={customNote}
          onChange={(e) => setCustomNote(e.target.value)}
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <p className="text-[11px] text-slate-400">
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
