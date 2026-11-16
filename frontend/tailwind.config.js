/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: { ink: '#16181d', paper: '#f6f5f1', line: '#dcd9d0', accent: '#0052cc' },
      fontFamily: { sans: ['"Malgun Gothic"', '"Apple SD Gothic Neo"', 'system-ui', 'sans-serif'], mono: ['Consolas', 'ui-monospace', 'monospace'] },
    },
  },
  plugins: [],
}
