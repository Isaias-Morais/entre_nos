export const THEME_STORAGE_KEY = 'entre-nos-theme';

export const ALLOWED_THEMES = ['system', 'light', 'dark'] as const;

export type ThemePreference = (typeof ALLOWED_THEMES)[number];
export type EffectiveTheme = 'light' | 'dark';

export const THEME_META_COLOR: Record<EffectiveTheme, string> = {
  light: '#FAF8F5',
  dark: '#141615',
};

function isAllowedTheme(value: unknown): value is ThemePreference {
  return (
    typeof value === 'string' &&
    (ALLOWED_THEMES as readonly string[]).includes(value)
  );
}

export function readThemePreference(): ThemePreference {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (isAllowedTheme(stored)) {
      return stored;
    }
  } catch {
    // Storage pode estar indisponível em navegação privada restrita.
  }
  return 'system';
}

export function writeThemePreference(preference: ThemePreference): void {
  const safeValue: ThemePreference = isAllowedTheme(preference)
    ? preference
    : 'system';
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, safeValue);
  } catch {
    // Fallback silencioso quando o storage estiver bloqueado.
  }
}

export function resolveEffectiveTheme(
  preference: ThemePreference,
): EffectiveTheme {
  if (preference === 'light' || preference === 'dark') {
    return preference;
  }
  if (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-color-scheme: dark)').matches
  ) {
    return 'dark';
  }
  return 'light';
}

export function applyThemeToDocument(preference: ThemePreference): EffectiveTheme {
  const safePreference: ThemePreference = isAllowedTheme(preference)
    ? preference
    : 'system';
  const effective = resolveEffectiveTheme(safePreference);

  if (typeof document !== 'undefined') {
    const root = document.documentElement;
    root.classList.remove('theme-light', 'theme-dark');
    if (safePreference === 'light') {
      root.classList.add('theme-light');
    } else if (safePreference === 'dark') {
      root.classList.add('theme-dark');
    }

    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute('content', THEME_META_COLOR[effective]);
    }
  }

  return effective;
}
