import { useId, type RefObject } from 'react';
import { ShieldAlert } from 'lucide-react';

export interface ShortCodeInputProps {
  value: string;
  onChange: (normalizedValue: string) => void;
  attemptsRemaining: number;
  maxAttempts?: number;
  error?: string | null;
  disabled?: boolean;
  locked?: boolean;
  inputRef?: RefObject<HTMLInputElement>;
}

const DEFAULT_MAX_ATTEMPTS = 5;

function stripShortCode(raw: string): string {
  return raw.replace(/[^A-Za-z0-9]/g, '').toUpperCase().slice(0, 8);
}

function formatShortCodeValue(raw: string): string {
  const cleaned = stripShortCode(raw);
  if (cleaned.length <= 4) {
    return cleaned;
  }
  return `${cleaned.slice(0, 4)}-${cleaned.slice(4, 8)}`;
}

export function ShortCodeInput({
  value,
  onChange,
  attemptsRemaining,
  maxAttempts = DEFAULT_MAX_ATTEMPTS,
  error = null,
  disabled = false,
  locked = false,
  inputRef,
}: ShortCodeInputProps) {
  const inputId = useId();
  const helperId = useId();
  const statusId = useId();

  const clampedAttempts = Math.max(0, Math.min(maxAttempts, attemptsRemaining));
  const isLocked = locked || clampedAttempts === 0;
  const isDisabled = disabled || isLocked;
  const displayValue = formatShortCodeValue(value);
  const hasError = Boolean(error) || isLocked;

  const describedBy = `${helperId} ${statusId}`;

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={inputId}
        className="block text-sm font-medium text-primary"
      >
        Código de 8 caracteres
      </label>

      <input
        ref={inputRef}
        id={inputId}
        type="text"
        inputMode="text"
        autoComplete="off"
        autoCorrect="off"
        autoCapitalize="characters"
        spellCheck={false}
        maxLength={9}
        placeholder="A7K9-M4P2"
        value={displayValue}
        disabled={isDisabled}
        aria-invalid={hasError || undefined}
        aria-describedby={describedBy}
        onChange={(event) => {
          onChange(stripShortCode(event.target.value));
        }}
        className={[
          'min-h-12 w-full rounded-xl border bg-surface px-4 py-3 text-center font-mono text-base font-semibold tracking-widest uppercase text-primary placeholder:text-secondary/70 tabular-nums',
          'disabled:cursor-not-allowed disabled:opacity-60 disabled:bg-offline-bg',
          hasError ? 'border-danger-text' : 'border-input',
        ]
          .filter(Boolean)
          .join(' ')}
      />

      <p id={helperId} className="text-xs text-secondary">
        Digite os 8 caracteres exibidos na tela do seu par.
      </p>

      {/* Altura mínima reservada para evitar CLS a cada tentativa */}
      <div id={statusId} className="min-h-[20px]" aria-live="polite">
        {isLocked ? (
          <p
            role="alert"
            className="flex items-center gap-1.5 text-sm font-medium text-danger-text"
          >
            <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>
              Muitas tentativas seguidas. Por segurança, esta confirmação foi
              encerrada.
            </span>
          </p>
        ) : error ? (
          <p role="alert" className="text-sm font-medium text-danger-text">
            {error}{' '}
            <span className="tabular-nums">
              (Tentativas restantes: {clampedAttempts} de {maxAttempts})
            </span>
          </p>
        ) : (
          <p className="text-xs font-medium text-secondary tabular-nums">
            Tentativas restantes: {clampedAttempts} de {maxAttempts}
          </p>
        )}
      </div>
    </div>
  );
}
