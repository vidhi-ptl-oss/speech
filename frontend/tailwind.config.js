/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'sans-serif'],
      },
      colors: {
        navy: {
          950: '#070B14',
          900: '#0F172A',
          800: '#162038',
          700: '#1E293B',
        },
        brand: {
          purple: '#7C3AED',
          blue: '#2563EB',
        },
      },
      boxShadow: {
        card: '0 1px 3px rgba(15, 23, 42, 0.05), 0 1px 2px rgba(15, 23, 42, 0.03)',
        soft: '0 10px 30px -12px rgba(15, 23, 42, 0.14)',
      },
    },
  },
  plugins: [],
};
