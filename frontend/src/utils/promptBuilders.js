export const MOOD_OPTIONS = [
  'Calm',
  'Hopeful',
  'Joyful',
  'Romantic',
  'Nostalgic',
  'Mysterious',
  'Melancholic',
  'Suspenseful',
  'Tense',
  'Heroic',
  'Epic',
  'Eerie',
  'Peaceful',
  'Playful',
  'Dreamy',
];

export const SETTING_OPTIONS = [
  { label: 'Rainy City Night', phrase: 'a rain-soaked city street glowing with soft reflections at night' },
  { label: 'Deep Space', phrase: 'the quiet vastness of deep space drifting past distant stars' },
  { label: 'Forest Dawn', phrase: 'a misty pine forest as golden dawn light breaks through the trees' },
  { label: 'Cozy Café', phrase: 'a warm, cozy café with soft amber lighting and gentle ambience' },
  { label: 'Rooftop Chase', phrase: 'a fast-paced rooftop pursuit across a dramatic city skyline' },
  { label: 'Haunted Corridor', phrase: 'a dim, echoing abandoned corridor filled with uneasy stillness' },
  { label: 'Ocean Sunset', phrase: 'a serene ocean horizon illuminated by a warm fading sunset' },
  { label: 'Quiet Study', phrase: 'a calm, focused study room during a peaceful late evening' },
];

export const GENRE_OPTIONS = [
  'Ambient',
  'Lo-Fi Hip-Hop',
  'Synthwave',
  'Neo-Classical',
  'Epic Orchestral',
  'Jazz Noir',
  'Acoustic Folk',
  'Cyberpunk',
  'Dark Ambient',
];

export const INSTRUMENT_OPTIONS = [
  'Felt Piano',
  'Cello',
  'Violin',
  'Analog Synth Pad',
  'Rhodes',
  'Muted Trumpet',
  'Upright Bass',
  'Acoustic Guitar',
  'Harp',
  'Taiko Drums',
  'Flute',
  'Choir',
];

export const TEMPO_BANDS = [
  { id: 'slow', label: 'Slow', range: '55–72 BPM', defaultBpm: 64 },
  { id: 'walking', label: 'Walking', range: '74–92 BPM', defaultBpm: 82 },
  { id: 'moderate', label: 'Moderate', range: '94–118 BPM', defaultBpm: 106 },
  { id: 'energetic', label: 'Energetic', range: '120–144 BPM', defaultBpm: 130 },
  { id: 'frantic', label: 'Frantic', range: '146–170 BPM', defaultBpm: 158 },
];

export const DURATION_OPTIONS = [10, 15, 20, 30, 45, 60];

export function intensityLabel(score) {
  if (score <= 2) return 'low';
  if (score <= 4) return 'low-to-medium';
  if (score <= 6) return 'moderate';
  if (score <= 8) return 'high';
  return 'very high';
}

export function buildMoodDescription({ moods = [], setting = '', intensity = 5 }) {
  const moodList = moods.filter(Boolean);
  const moodText =
    moodList.length === 0
      ? 'atmospheric and expressive'
      : moodList.length === 1
        ? moodList[0].toLowerCase()
        : moodList.length === 2
          ? `${moodList[0].toLowerCase()} and ${moodList[1].toLowerCase()}`
          : `${moodList[0].toLowerCase()}, ${moodList[1].toLowerCase()}, and ${moodList[2].toLowerCase()}`;

  const settingObj = SETTING_OPTIONS.find((s) => s.label === setting);
  const settingClause = settingObj
    ? ` set in ${settingObj.phrase}`
    : setting
      ? ` set in ${setting.toLowerCase()}`
      : '';

  const level = intensityLabel(intensity);
  return `A ${moodText} scene${settingClause}. The emotional energy should feel ${level} (${intensity}/10 intensity), creating a cohesive musical atmosphere tailored to this moment.`;
}

export function buildGuidedDescription({
  genre = '',
  instruments = [],
  tempoBpm = null,
  intensity = 5,
  durationSec = 30,
  customNote = '',
}) {
  const parts = [];
  if (genre) {
    parts.push(`Create a ${genre} background composition`);
  } else {
    parts.push('Create an expressive background composition');
  }

  if (instruments.length > 0) {
    parts.push(`featuring ${instruments.join(', ')}`);
  }

  const timingParts = [];
  if (tempoBpm) timingParts.push(`around ${tempoBpm} BPM`);
  timingParts.push(`${intensityLabel(intensity)} intensity (${intensity}/10)`);
  timingParts.push(`approximately ${durationSec} seconds long`);

  let sentence = `${parts.join(' ')}, ${timingParts.join(', ')}.`;
  if (customNote && customNote.trim()) {
    sentence = `${customNote.trim().replace(/\.?$/, '.')} ${sentence}`;
  }
  return sentence;
}
