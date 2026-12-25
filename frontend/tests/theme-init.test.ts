import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const themeInitScript = readFileSync(
  path.resolve(__dirname, '../public/theme-init.js'),
  'utf-8',
);

interface RunOptions {
  storedValue?: string | null;
  storageThrows?: boolean;
  prefersDark?: boolean;
  includeMeta?: boolean;
  initialClasses?: string[];
}

function runThemeInit({
  storedValue = null,
  storageThrows = false,
  prefersDark = false,
  includeMeta = true,
  initialClasses = [],
}: RunOptions = {}) {
  document.documentElement.className = '';
  if (initialClasses.length > 0) {
    document.documentElement.classList.add(...initialClasses);
  }

  document.head.innerHTML = includeMeta
    ? '<meta name="theme-color" content="#FAF8F5" />'
    : '';

  const getItem = storageThrows
    ? vi.fn(() => {
        throw new Error('localStorage unavailable');
      })
    : vi.fn(() => storedValue);

  const matchMedia = vi.fn((query: string) => ({
    matches: query === '(prefers-color-scheme: dark)' ? prefersDark : false,
    media: query,
    onchange: null,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
  }));

  const sandbox = {
    window: {
      localStorage: { getItem },
      matchMedia,
    },
    document,
  };

  vm.runInNewContext(themeInitScript, sandbox);

  const meta = document.querySelector('meta[name="theme-color"]');
  return {
    getItem,
    matchMedia,
    classList: document.documentElement.classList,
    themeColor: meta?.getAttribute('content') ?? null,
  };
}

describe('theme-init.js', () => {
  beforeEach(() => {
    document.documentElement.className = '';
    document.head.innerHTML = '';
  });

  it('aplica tema light e theme-color claro mesmo quando o sistema prefere escuro', () => {
    const result = runThemeInit({ storedValue: 'light', prefersDark: true });

    expect(result.classList.contains('theme-light')).toBe(true);
    expect(result.classList.contains('theme-dark')).toBe(false);
    expect(result.themeColor).toBe('#FAF8F5');
  });

  it('aplica tema dark e theme-color escuro mesmo quando o sistema prefere claro', () => {
    const result = runThemeInit({ storedValue: 'dark', prefersDark: false });

    expect(result.classList.contains('theme-dark')).toBe(true);
    expect(result.classList.contains('theme-light')).toBe(false);
    expect(result.themeColor).toBe('#141615');
  });

  it('mantém sem classe em system com prefers-color-scheme: dark e usa #141615', () => {
    const result = runThemeInit({
      storedValue: 'system',
      prefersDark: true,
      initialClasses: ['theme-light'],
    });

    expect(result.classList.contains('theme-light')).toBe(false);
    expect(result.classList.contains('theme-dark')).toBe(false);
    expect(result.themeColor).toBe('#141615');
  });

  it('mantém sem classe em system com prefers-color-scheme: light e usa #FAF8F5', () => {
    const result = runThemeInit({
      storedValue: 'system',
      prefersDark: false,
      initialClasses: ['theme-dark'],
    });

    expect(result.classList.contains('theme-light')).toBe(false);
    expect(result.classList.contains('theme-dark')).toBe(false);
    expect(result.themeColor).toBe('#FAF8F5');
  });

  it('ignora valores inválidos como __proto__ e evil-class, caindo para system', () => {
    for (const invalid of ['__proto__', 'evil-class', 'constructor', '']) {
      const result = runThemeInit({
        storedValue: invalid,
        prefersDark: false,
        initialClasses: ['theme-dark'],
      });

      expect(result.classList.contains('theme-light')).toBe(false);
      expect(result.classList.contains('theme-dark')).toBe(false);
      expect(result.classList.contains(`theme-${invalid}`)).toBe(false);
      expect(result.classList.length).toBe(0);
      expect(result.themeColor).toBe('#FAF8F5');
    }
  });

  it('cai para system sem erro quando localStorage.getItem lança exceção', () => {
    const result = runThemeInit({
      storageThrows: true,
      prefersDark: true,
    });

    expect(result.classList.contains('theme-light')).toBe(false);
    expect(result.classList.contains('theme-dark')).toBe(false);
    expect(result.themeColor).toBe('#141615');
  });

  it('não lança erro quando meta[name="theme-color"] está ausente', () => {
    const result = runThemeInit({
      storedValue: 'dark',
      includeMeta: false,
    });

    expect(result.classList.contains('theme-dark')).toBe(true);
    expect(result.themeColor).toBeNull();
  });
});
