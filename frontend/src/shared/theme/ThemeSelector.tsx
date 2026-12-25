import { useRef, type KeyboardEvent } from 'react';
import { Monitor, Moon, Sun } from 'lucide-react';
import { ALLOWED_THEMES, type ThemePreference } from './theme';
import { useTheme } from './ThemeProvider';

interface ThemeOption {
  value: ThemePreference;
  label: string;
  Icon: typeof Monitor;
}

const THEME_OPTIONS: readonly ThemeOption[] = [
  { value: 'system', label: 'Sistema', Icon: Monitor },
  { value: 'light', label: 'Claro', Icon: Sun },
  { value: 'dark', label: 'Escuro', Icon: Moon },
];

export interface ThemeSelectorProps {
  className?: string;
}

export function ThemeSelector({ className = '' }: ThemeSelectorProps) {
  const { preference, setPreference } = useTheme();
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const handleKeyDown = (
    event: KeyboardEvent<HTMLButtonElement>,
    index: number,
  ) => {
    let nextIndex: number | null = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
      nextIndex = (index + 1) % ALLOWED_THEMES.length;
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
      nextIndex = (index - 1 + ALLOWED_THEMES.length) % ALLOWED_THEMES.length;
    } else if (event.key === 'Home') {
      nextIndex = 0;
    } else if (event.key === 'End') {
      nextIndex = ALLOWED_THEMES.length - 1;
    }

    if (nextIndex === null) return;
    event.preventDefault();
    const nextOption = THEME_OPTIONS[nextIndex];
    if (!nextOption) return;
    setPreference(nextOption.value);
    buttonRefs.current[nextIndex]?.focus();
  };

  return (
    <div className={className}>
      <div
        role="radiogroup"
        aria-label="Aparência do aplicativo"
        className="grid grid-cols-3 gap-2"
      >
        {THEME_OPTIONS.map(({ value, label, Icon }, index) => {
          const isSelected = preference === value;
          return (
            <button
              key={value}
              ref={(element) => {
                buttonRefs.current[index] = element;
              }}
              type="button"
              role="radio"
              aria-checked={isSelected}
              tabIndex={isSelected ? 0 : -1}
              onClick={() => setPreference(value)}
              onKeyDown={(event) => handleKeyDown(event, index)}
              className={[
                'min-h-11 min-w-11 flex items-center justify-center gap-1.5 rounded-xl border px-2 py-2 text-sm font-medium transition-colors motion-reduce:transition-none',
                isSelected
                  ? 'border-accent-primary bg-accent-primary text-on-accent'
                  : 'border-input bg-surface text-primary hover:bg-app',
              ].join(' ')}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>
      <p className="mt-2 text-xs text-secondary">
        Salvo apenas neste aparelho.
      </p>
    </div>
  );
}
