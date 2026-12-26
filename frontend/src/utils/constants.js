export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/$/, '');

export const SERVER_ORIGIN = API_BASE_URL.replace(/\/api\/v1$/, '');

export function resolveBackendUrl(pathOrUrl) {
  if (!pathOrUrl) return '';
  if (pathOrUrl.startsWith('http://') || pathOrUrl.startsWith('https://')) {
    return pathOrUrl;
  }
  return `${SERVER_ORIGIN}${pathOrUrl.startsWith('/') ? '' : '/'}${pathOrUrl}`;
}

export const QUICK_PRESETS = [
  {
    label: 'Rainy Noir Alley',
    mood: 'mysterious, melancholic',
    description:
      'A lone detective walking slowly down a rain-soaked neon alleyway at midnight, reflecting on an unsolved case.',
  },
  {
    label: 'Deep Space Orbit',
    mood: 'awe, solitude',
    description:
      'An astronaut floating quietly in a dimly lit cockpit watching Earth slowly disappear behind the lunar horizon.',
  },
  {
    label: 'Rooftop Chase',
    mood: 'urgent, intense',
    description:
      'A frantic high-speed chase across rain-slick city rooftops at dusk with sirens echoing below.',
  },
  {
    label: 'Cozy Rainy Café',
    mood: 'warm, serene',
    description:
      'A quiet wooden coffee shop filled with amber lamps, rain tapping softly against the window, ideal for late-night reading.',
  },
  {
    label: 'Sunrise Summit',
    mood: 'hopeful, uplifting',
    description:
      'Golden morning sunlight breaking over misty mountain peaks after an exhausting overnight climb.',
  },
];

export const PROJECT_TYPES = [
  { value: 'film', label: 'Short Film / Video' },
  { value: 'game', label: 'Video Game' },
  { value: 'podcast', label: 'Podcast / Audio Drama' },
  { value: 'video', label: 'YouTube / Creator Content' },
  { value: 'general', label: 'General Storyboard' },
];

export const EMOTION_FILTER_OPTIONS = [
  'Awe',
  'Melancholy',
  'Suspense',
  'Triumph',
  'Nostalgia',
  'Serene',
  'Dread',
  'Joy',
  'Hopeful',
  'Tension',
];

export const COLLECTION_COLORS = [
  '#6366f1',
  '#8b5cf6',
  '#22d3ee',
  '#10b981',
  '#f59e0b',
  '#f43f5e',
];
