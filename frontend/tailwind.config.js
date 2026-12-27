/** @type {import('tailwindcss').Config} */
const withOpacity = (cssVar) => `rgb(var(${cssVar}) / <alpha-value>)`;

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Ocean Blue primary scale
        ocean: {
          50: '#eff8ff',
          100: '#dff0ff',
          200: '#b8e1ff',
          300: '#78c9ff',
          400: '#33aeff',
          500: '#0b8fe6',
          600: '#0071c4',
          700: '#01599f',
          800: '#064b83',
          900: '#0b3f6d',
          950: '#072849',
          accent: withOpacity('--ocean-accent'),
          'accent-hover': withOpacity('--ocean-accent-hover'),
          soft: withOpacity('--ocean-accent-soft'),
          glow: withOpacity('--ocean-glow'),
        },
        // Navy blue scale for sidebar & dark surfaces
        navy: {
          50: '#eef3fa',
          100: '#d9e4f2',
          200: '#b7cae5',
          300: '#88a8d4',
          400: '#5680bc',
          500: '#355fa0',
          600: '#264984',
          700: '#1e3a6b',
          800: '#162d55',
          900: '#0f203d',
          950: '#081226',
        },
        // Theme-aware semantic tokens
        surface: {
          canvas: withOpacity('--surface-canvas'),
          'canvas-alt': withOpacity('--surface-canvas-alt'),
          card: withOpacity('--surface-card'),
          'card-alt': withOpacity('--surface-card-alt'),
          elevated: withOpacity('--surface-elevated'),
          input: withOpacity('--surface-input'),
          navbar: withOpacity('--surface-navbar'),
          player: withOpacity('--surface-player'),
          sidebar: withOpacity('--surface-sidebar'),
          'sidebar-elevated': withOpacity('--surface-sidebar-elevated'),
          'sidebar-hover': withOpacity('--surface-sidebar-hover'),
        },
        ink: {
          primary: withOpacity('--ink-primary'),
          secondary: withOpacity('--ink-secondary'),
          muted: withOpacity('--ink-muted'),
          inverse: withOpacity('--ink-inverse'),
          sidebar: withOpacity('--ink-sidebar'),
          'sidebar-muted': withOpacity('--ink-sidebar-muted'),
        },
        line: {
          subtle: withOpacity('--line-subtle'),
          DEFAULT: withOpacity('--line-default'),
          strong: withOpacity('--line-strong'),
          sidebar: withOpacity('--line-sidebar'),
        },
        // Legacy palettes preserved intact until Stages 2-5 migrate components
        studio: {
          950: '#07090f',
          900: '#0d111b',
          850: '#121826',
          800: '#182033',
          700: '#24304a',
          600: '#334366',
        },
        accent: {
          indigo: '#6366f1',
          violet: '#8b5cf6',
          cyan: '#22d3ee',
          emerald: '#10b981',
          amber: '#f59e0b',
          rose: '#f43f5e',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
      },
      borderRadius: {
        card: '1rem',
        'card-lg': '1.25rem',
      },
      boxShadow: {
        ocean: '0 8px 24px -6px rgba(0, 113, 196, 0.28)',
        'ocean-lg': '0 14px 36px -10px rgba(0, 113, 196, 0.35)',
        card: '0 4px 20px -4px rgba(11, 31, 58, 0.08), 0 1px 3px rgba(11, 31, 58, 0.05)',
        'card-dark': '0 10px 30px -8px rgba(3, 8, 20, 0.55), 0 1px 3px rgba(3, 8, 20, 0.35)',
        player: '0 -8px 32px -6px rgba(11, 31, 58, 0.14)',
        'player-dark': '0 -10px 36px -6px rgba(2, 6, 18, 0.65)',
      },
    },
  },
  plugins: [],
};
