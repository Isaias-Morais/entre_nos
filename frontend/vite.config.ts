import path from 'node:path';
import { fileURLToPath } from 'node:url';
import react from '@vitejs/plugin-react';
import { VitePWA } from 'vite-plugin-pwa';
import { defineConfig } from 'vitest/config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));

export const API_NETWORK_ONLY_MATCHER = ({ url }: { url: URL }): boolean =>
  url.pathname === '/api' ||
  url.pathname.startsWith('/api/') ||
  url.pathname === '/healthz' ||
  url.pathname === '/readyz';

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: 'autoUpdate',
      injectRegister: null,
      includeAssets: [
        'theme-init.js',
        'sw-purge.js',
        'sw-push.js',
        'qr-scanner-worker.js',
        'icons/icon-192.png',
        'icons/icon-512.png',
        'icons/icon-maskable-512.png',
      ],
      manifest: {
        name: 'Entre Nós',
        short_name: 'Entre Nós',
        lang: 'pt-BR',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        background_color: '#FAF8F5',
        theme_color: '#FAF8F5',
        icons: [
          {
            src: '/icons/icon-192.png',
            sizes: '192x192',
            type: 'image/png',
          },
          {
            src: '/icons/icon-512.png',
            sizes: '512x512',
            type: 'image/png',
          },
          {
            src: '/icons/icon-maskable-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        globPatterns: ['**/*.{js,css,html,ico,png,svg,webmanifest}'],
        navigateFallback: '/index.html',
        navigateFallbackDenylist: [/^\/api(?:\/|$)/, /^\/healthz$/, /^\/readyz$/],
        importScripts: ['sw-purge.js', 'sw-push.js'],
        runtimeCaching: [
          {
            urlPattern: API_NETWORK_ONLY_MATCHER,
            handler: 'NetworkOnly',
          },
        ],
      },
    }),
  ],
  resolve: {
    alias: [
      {
        find: '@',
        replacement: path.resolve(__dirname, 'src'),
      },
      {
        find: /^(?:\.\/)?.*qr-scanner-worker\.min\.js$/,
        replacement: path.resolve(
          __dirname,
          'src/features/reunion/qrScannerWorkerShim.ts',
        ),
      },
    ],
  },
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
      '/healthz': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
      '/readyz': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: 'jsdom',
    include: ['tests/**/*.test.ts', 'src/**/*.test.ts'],
  },
});
