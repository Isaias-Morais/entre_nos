// @vitest-environment node
import { readFileSync } from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';
import { describe, expect, it, vi } from 'vitest';
import { API_NETWORK_ONLY_MATCHER } from '../vite.config';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');

describe('PWA / Service Worker config', () => {
  it('sw-purge.js remove caches de runtime e preserva workbox-precache', async () => {
    const swPurgeSource = readFileSync(
      path.join(frontendRoot, 'public', 'sw-purge.js'),
      'utf-8',
    );

    expect(swPurgeSource).not.toMatch(/\beval\s*\(|new\s+Function/);

    const existingCaches = new Set([
      'workbox-precache-v2-http://localhost/',
      'entre-nos-runtime-v1',
      'user-temp-cache',
    ]);
    const deleted: string[] = [];
    const listeners = new Map<string, (event: unknown) => void>();

    const sandbox = {
      self: {
        addEventListener: (name: string, fn: (event: unknown) => void) => {
          listeners.set(name, fn);
        },
      },
      caches: {
        keys: vi.fn(async () => Array.from(existingCaches)),
        delete: vi.fn(async (name: string) => {
          deleted.push(name);
          return existingCaches.delete(name);
        }),
      },
    };

    vm.runInNewContext(swPurgeSource, sandbox);

    const messageHandler = listeners.get('message');
    expect(messageHandler).toBeDefined();

    // Mensagem diferente não deve purgar nada
    let waitPromise: Promise<unknown> | undefined;
    messageHandler?.({
      data: { type: 'OTHER_EVENT' },
      waitUntil: (p: Promise<unknown>) => {
        waitPromise = p;
      },
    });
    expect(waitPromise).toBeUndefined();
    expect(deleted).toEqual([]);

    // PURGE_USER_CACHE deve deletar caches de runtime e manter precache
    const replyPort = { postMessage: vi.fn() };
    messageHandler?.({
      data: { type: 'PURGE_USER_CACHE' },
      ports: [replyPort],
      waitUntil: (p: Promise<unknown>) => {
        waitPromise = p;
      },
    });
    await waitPromise;

    expect(deleted).toEqual(['entre-nos-runtime-v1', 'user-temp-cache']);
    expect(existingCaches.has('workbox-precache-v2-http://localhost/')).toBe(true);
    expect(replyPort.postMessage).toHaveBeenCalledWith({ ok: true });
  });

  it('API_NETWORK_ONLY_MATCHER aplica NetworkOnly em /api, /api/*, /healthz e /readyz', () => {
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/api') })).toBe(true);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/api/v1/home') })).toBe(true);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/healthz') })).toBe(true);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/readyz') })).toBe(true);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/') })).toBe(false);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/api-docs-page') })).toBe(false);
    expect(API_NETWORK_ONLY_MATCHER({ url: new URL('https://app.local/assets/index.js') })).toBe(false);
  });

  it('index.html não possui <script> ou <style> inline e carrega /theme-init.js externo', () => {
    const indexHtml = readFileSync(path.join(frontendRoot, 'index.html'), 'utf-8');
    const inlineScripts = [
      ...indexHtml.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi),
    ].filter((match) => !/\bsrc\s*=/i.test(match[1] ?? '') || (match[2] ?? '').trim().length > 0);

    expect(inlineScripts).toHaveLength(0);
    expect(indexHtml).not.toMatch(/<style\b/i);
    expect(indexHtml).toMatch(/<script\s+src="\/theme-init\.js"\s*><\/script>/i);
  });

  it('vite.config.ts mantém injectRegister: null, NetworkOnly e importScripts sw-purge.js + sw-push.js', () => {
    const configSource = readFileSync(path.join(frontendRoot, 'vite.config.ts'), 'utf-8');
    expect(configSource).toMatch(/injectRegister:\s*null/);
    expect(configSource).toMatch(/handler:\s*'NetworkOnly'/);
    expect(configSource).toMatch(/importScripts:\s*\['sw-purge\.js',\s*'sw-push\.js'\]/);
    expect(configSource).toMatch(/navigateFallbackDenylist:/);
  });
});
