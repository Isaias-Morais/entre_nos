import type { Config } from 'tailwindcss';

// Os tokens CSS de cor/tipografia dos temas Claro e Escuro entram na Fase 10.
const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: ['class', '.theme-dark'],
  theme: {
    extend: {},
  },
  plugins: [],
};

export default config;
