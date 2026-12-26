import js from '@eslint/js';
import globals from 'globals';
import reactHooks from 'eslint-plugin-react-hooks';
import reactRefresh from 'eslint-plugin-react-refresh';
import tseslint from 'typescript-eslint';

const FEATURES = ['auth', 'pair', 'home', 'reunion', 'history', 'privacy'];

const APP_PATTERNS = [
  '@/app',
  '@/app/**',
  '../app',
  '../app/**',
  '../../app',
  '../../app/**',
];

const featureBoundaryConfigs = FEATURES.map((feature) => {
  const otherPatterns = FEATURES.filter((other) => other !== feature).flatMap(
    (other) => [
      `@/features/${other}`,
      `@/features/${other}/**`,
      `../${other}`,
      `../${other}/**`,
      `../../${other}`,
      `../../${other}/**`,
    ],
  );

  return {
    files: [`src/features/${feature}/**/*.{ts,tsx}`],
    rules: {
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: [...APP_PATTERNS, ...otherPatterns],
              message: `Fronteira arquitetural (ADR-017): siga o fluxo unidirecional app -> features -> shared. A feature "${feature}" não pode importar de "app" nem diretamente de outra feature.`,
            },
          ],
        },
      ],
    },
  };
});

export default tseslint.config(
  {
    ignores: [
      'dist',
      'dev-dist',
      'node_modules',
      'src/shared/api/generated.ts',
      'public/qr-scanner-worker.js',
    ],
  },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [js.configs.recommended, ...tseslint.configs.recommended],
    languageOptions: {
      ecmaVersion: 2022,
      globals: globals.browser,
    },
    plugins: {
      'react-hooks': reactHooks,
      'react-refresh': reactRefresh,
    },
    rules: {
      ...reactHooks.configs.recommended.rules,
      'react-refresh/only-export-components': [
        'warn',
        { allowConstantExport: true },
      ],
    },
  },
  {
    files: ['public/theme-init.js'],
    extends: [js.configs.recommended],
    languageOptions: {
      ecmaVersion: 2015,
      sourceType: 'script',
      globals: globals.browser,
    },
    rules: {
      'no-unused-vars': ['error', { caughtErrors: 'none' }],
    },
  },
  {
    files: ['public/sw-purge.js', 'public/sw-push.js'],
    extends: [js.configs.recommended],
    languageOptions: {
      ecmaVersion: 2018,
      sourceType: 'script',
      globals: globals.serviceworker,
    },
    rules: {
      'no-unused-vars': ['error', { caughtErrors: 'none' }],
    },
  },
  {
    files: ['tests/**/*.ts', 'vite.config.ts'],
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.node,
      },
    },
  },
  {
    files: ['src/shared/**/*.{ts,tsx}'],
    rules: {
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: [
                ...APP_PATTERNS,
                '@/features',
                '@/features/**',
                '../features',
                '../features/**',
                '../../features',
                '../../features/**',
              ],
              message:
                'Fronteira arquitetural (ADR-017): siga o fluxo unidirecional app -> features -> shared. Módulos em "src/shared" não podem importar de "app" nem de "features".',
            },
          ],
        },
      ],
    },
  },
  ...featureBoundaryConfigs,
);
