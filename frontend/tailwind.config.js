/** @type {import('tailwindcss').Config} */
export default {
  content: ['./*.html', './src/**/*.js'],
  theme: {
    extend: {
      colors: {
        // Dark navy palette from docs/design/navigation.html
        'navy-900': '#0a0f1e',
        'navy-800': '#0f172a',
        'navy-700': '#1e293b',
        'navy-600': '#334155',
        // Theme colours come from the campus branding at runtime (CSS variables).
        brand: 'rgb(var(--brand-rgb) / <alpha-value>)',
        accent: 'rgb(var(--accent-rgb) / <alpha-value>)',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
