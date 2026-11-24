import type { Config } from 'tailwindcss';

const config: Config = {
  content: [
    './app/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './lib/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#fdf2ff',
          100: '#fbc9f7',
          200: '#f598f0',
          300: '#e45fd8',
          400: '#c91fb1',
          500: '#a0137e',
          600: '#7f1169',
          700: '#671056',
          800: '#550f48',
          900: '#48123f',
        },
      },
    },
  },
  plugins: [],
};

export default config;
