/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#050505',
        surface: '#0D0D0D',
        raised: '#141414',
        line: 'rgba(255,255,255,0.08)',
        ink: '#F5F5F5',
        muted: '#9A9A9A',
        up: '#34D399',
        down: '#F87171',
        caution: '#FBBF24',
        info: '#60A5FA',
      },
      fontFamily: {
        heading: ['"Outfit Variable"', 'system-ui', 'sans-serif'],
        sans: ['"Inter Variable"', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono Variable"', 'ui-monospace', 'monospace'],
      },
      borderRadius: { card: '16px' },
      boxShadow: { glow: '0 0 120px 20px rgba(255,255,255,0.06)' },
    },
  },
  plugins: [],
}
