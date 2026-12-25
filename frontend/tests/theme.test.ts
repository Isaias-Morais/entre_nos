import { beforeEach, describe, expect, it, vi } from 'vitest';
import {
  ALLOWED_THEMES,
  applyThemeToDocument,
  readThemePreference,
  resolveEffectiveTheme,
  THEME_META_COLOR,
  THEME_STORAGE_KEY,
  writeThemePreference,
  type ThemePreference,
} from '@/shared/theme';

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

function mockMatchMedia(prefersDark: boolean) {
  Object.defineProperty(window, 'matchMedia', {
    writable: true,
    configurable: true,
    value: vi.fn((query: string) => ({
      matches: query === '(prefers-color-scheme: dark)' ? prefersDark : false,
      media: query,
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })),
  });
}

describe('theme utilities', () => {
  beforeEach(() => {
    Object.defineProperty(window, 'localStorage', {
      configurable: true,
      writable: true,
      value: createMemoryStorage(),
    });
    document.documentElement.className = '';
    document.head.innerHTML = '<meta name="theme-color" content="#FAF8F5" />';
    mockMatchMedia(false);
  });

  it('usa apenas a chave entre-nos-theme e allowlist estrita', () => {
    expect(THEME_STORAGE_KEY).toBe('entre-nos-theme');
    expect(ALLOWED_THEMES).toEqual(['system', 'light', 'dark']);
  });

  it('lê e grava preferências válidas no localStorage', () => {
    for (const pref of ALLOWED_THEMES) {
      writeThemePreference(pref);
      expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe(pref);
      expect(readThemePreference()).toBe(pref);
    }
  });

  it('ignora valores inválidos e cai para system (defesa contra class injection)', () => {
    for (const invalid of ['__proto__', 'constructor', 'evil-class', '']) {
      window.localStorage.setItem(THEME_STORAGE_KEY, invalid);
      expect(readThemePreference()).toBe('system');

      writeThemePreference(invalid as ThemePreference);
      expect(window.localStorage.getItem(THEME_STORAGE_KEY)).toBe('system');
    }
  });

  it('resolve tema efetivo conforme preferência e prefers-color-scheme', () => {
    mockMatchMedia(true);
    expect(resolveEffectiveTheme('system')).toBe('dark');
    expect(resolveEffectiveTheme('light')).toBe('light');
    expect(resolveEffectiveTheme('dark')).toBe('dark');

    mockMatchMedia(false);
    expect(resolveEffectiveTheme('system')).toBe('light');
  });

  it('aplica classes e meta theme-color corretamente no documento', () => {
    mockMatchMedia(true);
    const meta = document.querySelector('meta[name="theme-color"]');

    expect(applyThemeToDocument('light')).toBe('light');
    expect(document.documentElement.classList.contains('theme-light')).toBe(true);
    expect(document.documentElement.classList.contains('theme-dark')).toBe(false);
    expect(meta?.getAttribute('content')).toBe(THEME_META_COLOR.light);

    expect(applyThemeToDocument('dark')).toBe('dark');
    expect(document.documentElement.classList.contains('theme-dark')).toBe(true);
    expect(document.documentElement.classList.contains('theme-light')).toBe(false);
    expect(meta?.getAttribute('content')).toBe(THEME_META_COLOR.dark);

    expect(applyThemeToDocument('system')).toBe('dark');
    expect(document.documentElement.classList.contains('theme-dark')).toBe(false);
    expect(document.documentElement.classList.contains('theme-light')).toBe(false);
    expect(meta?.getAttribute('content')).toBe(THEME_META_COLOR.dark);
  });
});
