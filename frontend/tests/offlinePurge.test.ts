import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  OFFLINE_SNAPSHOT_STORAGE_KEY,
  purgeUserCaches,
  readOfflineSnapshot,
  saveOfflineSnapshot,
  type OfflineHomeSnapshot,
} from '@/shared/pwa/offlineSnapshot';
import { THEME_STORAGE_KEY } from '@/shared/theme/theme';

function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear: () => {
      store.clear();
    },
    getItem: (key: string) => store.get(key) ?? null,
    key: (index: number) => Array.from(store.keys())[index] ?? null,
    removeItem: (key: string) => {
      store.delete(key);
    },
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
  };
}

describe('offlineSnapshot e purgeUserCaches (ARQ-07)', () => {
  const originalServiceWorker = Object.getOwnPropertyDescriptor(
    navigator,
    'serviceWorker',
  );

  beforeEach(() => {
    Object.defineProperty(window, 'localStorage', {
      configurable: true,
      writable: true,
      value: createMemoryStorage(),
    });
    window.localStorage.clear();
  });

  afterEach(() => {
    if (originalServiceWorker) {
      Object.defineProperty(navigator, 'serviceWorker', originalServiceWorker);
    } else {
      Reflect.deleteProperty(navigator, 'serviceWorker');
    }
  });

  it('saveOfflineSnapshot e readOfflineSnapshot descartam e-mail, token, senha e código curto', () => {
    const poisoned = {
      savedAtUtc: '2026-12-25T14:00:00.000Z',
      state: 'active',
      scheduledForUtc: '2026-12-30T20:00:00.000Z',
      plannedTimeZoneIana: 'America/Sao_Paulo',
      daysSinceLast: 12,
      lastReunionAtUtc: '2026-12-13T18:00:00.000Z',
      reunionToday: false,
      isMeetingOverdue: false,
      email: 'segredo@example.com',
      token: 'super-secret-token',
      password: 'senha-super-secreta',
      shortCode: 'A7K9M4P2',
      qrPayload: 'qr-secret-payload',
    } as OfflineHomeSnapshot & Record<string, unknown>;

    saveOfflineSnapshot(poisoned);

    const raw = window.localStorage.getItem(OFFLINE_SNAPSHOT_STORAGE_KEY) ?? '';
    expect(raw).not.toContain('segredo@example.com');
    expect(raw).not.toContain('super-secret-token');
    expect(raw).not.toContain('senha-super-secreta');
    expect(raw).not.toContain('A7K9M4P2');
    expect(raw).not.toContain('qr-secret-payload');

    const loaded = readOfflineSnapshot();
    expect(loaded).toEqual({
      savedAtUtc: '2026-12-25T14:00:00.000Z',
      state: 'active',
      scheduledForUtc: '2026-12-30T20:00:00.000Z',
      plannedTimeZoneIana: 'America/Sao_Paulo',
      daysSinceLast: 12,
      lastReunionAtUtc: '2026-12-13T18:00:00.000Z',
      reunionToday: false,
      isMeetingOverdue: false,
    });
  });

  it('readOfflineSnapshot retorna null se o conteúdo salvo estiver corrompido', () => {
    window.localStorage.setItem(OFFLINE_SNAPSHOT_STORAGE_KEY, '{invalido');
    expect(readOfflineSnapshot()).toBeNull();

    window.localStorage.setItem(
      OFFLINE_SNAPSHOT_STORAGE_KEY,
      JSON.stringify({ state: 'active' }),
    );
    expect(readOfflineSnapshot()).toBeNull();
  });

  it('purgeUserCaches apaga snapshot offline, envia PURGE_USER_CACHE ao SW e preserva entre-nos-theme', async () => {
    const controllerPostMessage = vi.fn();
    const activePostMessage = vi.fn();
    const waitingPostMessage = vi.fn();

    Object.defineProperty(navigator, 'serviceWorker', {
      configurable: true,
      writable: true,
      value: {
        controller: { postMessage: controllerPostMessage },
        getRegistration: vi.fn(async () => ({
          active: { postMessage: activePostMessage },
          waiting: { postMessage: waitingPostMessage },
        })),
      },
    });

    window.localStorage.setItem(THEME_STORAGE_KEY, 'dark');
    saveOfflineSnapshot({
      savedAtUtc: '2026-12-25T14:00:00.000Z',
      state: 'active',
      scheduledForUtc: null,
      plannedTimeZoneIana: null,
      daysSinceLast: 5,
      lastReunionAtUtc: '2026-12-20T18:00:00.000Z',
      reunionToday: false,
      isMeetingOverdue: false,
    });

    expect(window.localStorage.getItem(OFFLINE_SNAPSHOT_STORAGE_KEY)).not.toBeNull();

    await purgeUserCaches();

    expect(window.localStorage.getItem(OFFLINE_SNAPSHOT_STORAGE_KEY)).toBeNull();
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('dark');
    expect(controllerPostMessage).toHaveBeenCalledWith({
      type: 'PURGE_USER_CACHE',
    });
    expect(activePostMessage).toHaveBeenCalledWith({
      type: 'PURGE_USER_CACHE',
    });
    expect(waitingPostMessage).toHaveBeenCalledWith({
      type: 'PURGE_USER_CACHE',
    });
  });

  it('purgeUserCaches funciona de forma segura mesmo sem serviceWorker registrado', async () => {
    Reflect.deleteProperty(navigator, 'serviceWorker');
    window.localStorage.setItem(THEME_STORAGE_KEY, 'light');
    saveOfflineSnapshot({
      savedAtUtc: '2026-12-25T14:00:00.000Z',
      state: 'unpaired',
      scheduledForUtc: null,
      plannedTimeZoneIana: null,
      daysSinceLast: null,
      lastReunionAtUtc: null,
      reunionToday: false,
      isMeetingOverdue: false,
    });

    await purgeUserCaches();

    expect(window.localStorage.getItem(OFFLINE_SNAPSHOT_STORAGE_KEY)).toBeNull();
    expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('light');
  });
});
