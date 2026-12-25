import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: ['class', '.theme-dark'],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'system-ui',
          '-apple-system',
          '"Segoe UI"',
          'Roboto',
          '"Helvetica Neue"',
          'Arial',
          'sans-serif',
        ],
        mono: [
          'ui-monospace',
          'SFMono-Regular',
          'Menlo',
          'Monaco',
          'Consolas',
          'monospace',
        ],
      },
      colors: {
        'accent-primary': 'var(--accent-primary)',
        'on-accent': 'var(--on-accent)',
        'accent-primary-hover': 'var(--accent-primary-hover)',
        'badge-today-bg': 'var(--badge-today-bg)',
        'badge-today-text': 'var(--badge-today-text)',
        'focus-ring': 'var(--focus-ring)',
        'success-bg': 'var(--success-bg)',
        'success-text': 'var(--success-text)',
        'warning-bg': 'var(--warning-bg)',
        'warning-text': 'var(--warning-text)',
        'danger-bg': 'var(--danger-bg)',
        'danger-text': 'var(--danger-text)',
        'danger-solid': 'var(--danger-solid)',
        'on-danger-solid': 'var(--on-danger-solid)',
        'info-bg': 'var(--info-bg)',
        'info-text': 'var(--info-text)',
        'offline-bg': 'var(--offline-bg)',
        'offline-text': 'var(--offline-text)',
        'qr-fg': 'var(--qr-fg)',
        'qr-bg': 'var(--qr-bg)',
        'border-subtle': 'var(--border-subtle)',
        'border-input': 'var(--border-input)',
        'text-primary': 'var(--text-primary)',
        'text-secondary': 'var(--text-secondary)',
      },
      backgroundColor: {
        app: 'var(--bg-app)',
        surface: 'var(--bg-surface)',
      },
      borderColor: {
        subtle: 'var(--border-subtle)',
        input: 'var(--border-input)',
      },
      textColor: {
        primary: 'var(--text-primary)',
        secondary: 'var(--text-secondary)',
      },
      boxShadow: {
        card: 'var(--shadow-card)',
      },
      maxWidth: {
        app: '480px',
      },
    },
  },
  plugins: [],
};

export default config;
