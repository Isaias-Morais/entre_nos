import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  clearLastLocalNote,
  LAST_NOTE_CACHE_NAME,
  LAST_NOTE_REQUEST_PATH,
  readLastLocalNote,
} from '@/shared/pwa/lastNote';
import {
  extractSubscriptionKeys,
  isWebPushSupported,
  urlBase64ToUint8Array,
} from '@/shared/pwa/webPush';

function createMemoryCaches(): CacheStorage {
  const store = new Map<string, Map<string, Response>>();

  return {
    async open(cacheName: string) {
      let entries = store.get(cacheName);
      if (!entries) {
        entries = new Map<string, Response>();
        store.set(cacheName, entries);
      }
      return {
        async match(request: RequestInfo | URL) {
          const key =
            typeof request === 'string'
              ? request
              : request instanceof URL
                ? request.pathname
                : new URL(request.url, 'http://localhost').pathname;
          return entries?.get(key)?.clone();
        },
        async put(request: RequestInfo | URL, response: Response) {
          const key =
            typeof request === 'string'
              ? request
              : request instanceof URL
                ? request.pathname
                : new URL(request.url, 'http://localhost').pathname;
          entries?.set(key, response.clone());
        },
      } as unknown as Cache;
    },
    async delete(cacheName: string) {
      return store.delete(cacheName);
    },
    async has(cacheName: string) {
      return store.has(cacheName);
    },
    async keys() {
      return Array.from(store.keys());
    },
    async match() {
      return undefined;
    },
  } as unknown as CacheStorage;
}

describe('Web Push e último carinho local (zero Supabase)', () => {
  const originalCaches = Object.getOwnPropertyDescriptor(globalThis, 'caches');

  beforeEach(() => {
    Object.defineProperty(globalThis, 'caches', {
      configurable: true,
      writable: true,
      value: createMemoryCaches(),
    });
  });

  afterEach(() => {
    if (originalCaches) {
      Object.defineProperty(globalThis, 'caches', originalCaches);
    } else {
      Reflect.deleteProperty(globalThis, 'caches');
    }
    vi.restoreAllMocks();
  });

  it('urlBase64ToUint8Array converte chave VAPID base64url corretamente', () => {
    // "Hello!" -> "SGVsbG8h"
    const bytes = urlBase64ToUint8Array('SGVsbG8h');
    expect(Array.from(bytes)).toEqual([72, 101, 108, 108, 111, 33]);
  });

  it('extractSubscriptionKeys serializa p256dh e auth em base64url sem padding', () => {
    const p256dh = new Uint8Array([251, 255, 254, 1]).buffer;
    const auth = new Uint8Array([1, 2, 3, 4]).buffer;
    const fakeSub = {
      endpoint: 'https://fcm.googleapis.com/fcm/send/abc',
      getKey: (name: string) =>
        name === 'p256dh' ? p256dh : name === 'auth' ? auth : null,
    } as unknown as PushSubscription;

    const extracted = extractSubscriptionKeys(fakeSub);
    expect(extracted).not.toBeNull();
    expect(extracted?.endpoint).toBe(fakeSub.endpoint);
    expect(extracted?.p256dh).not.toMatch(/[+/=]/);
    expect(extracted?.auth).not.toMatch(/[+/=]/);
  });

  it('readLastLocalNote lê e clearLastLocalNote apaga o recado salvo apenas localmente', async () => {
    expect(await readLastLocalNote()).toBeNull();

    const cache = await caches.open(LAST_NOTE_CACHE_NAME);
    await cache.put(
      LAST_NOTE_REQUEST_PATH,
      new Response(
        JSON.stringify({
          from: 'Alice',
          text: 'Tô com saudade ❤️',
          sent_at_utc: '2026-12-26T15:00:00Z',
        }),
        { headers: { 'Content-Type': 'application/json' } },
      ),
    );

    const note = await readLastLocalNote();
    expect(note).toEqual({
      from: 'Alice',
      text: 'Tô com saudade ❤️',
      sent_at_utc: '2026-12-26T15:00:00Z',
    });

    await clearLastLocalNote();
    expect(await readLastLocalNote()).toBeNull();
  });

  it('isWebPushSupported retorna false quando PushManager não está disponível (ex.: jsdom)', () => {
    expect(isWebPushSupported()).toBe(false);
  });
});
