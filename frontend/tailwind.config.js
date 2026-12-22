/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f4f9',
          100: '#dce5f2',
          200: '#b8cbe4',
          300: '#89a7cf',
          400: '#5a7fb5',
          500: '#3c6196',
          600: '#2d4b7a',
          700: '#233b62',
          800: '#1b2d4b',
          900: '#132037',
          950: '#0b1424',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
