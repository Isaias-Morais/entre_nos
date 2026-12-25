import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Loader2 } from 'lucide-react';

export interface SecondaryButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> {
  children: ReactNode;
  loading?: boolean;
  loadingLabel?: string;
  fullWidth?: boolean;
}

export function SecondaryButton({
  children,
  loading = false,
  loadingLabel = 'Carregando…',
  fullWidth = true,
  disabled = false,
  className = '',
  type = 'button',
  ...rest
}: SecondaryButtonProps) {
  const isDisabled = disabled || loading;

  return (
    <button
      {...rest}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      className={[
        'min-h-11 min-w-11 inline-flex items-center justify-center gap-2 rounded-xl border border-input bg-surface px-4 py-2.5 text-sm font-semibold text-primary transition-colors motion-reduce:transition-none',
        fullWidth ? 'w-full' : '',
        isDisabled
          ? 'cursor-not-allowed opacity-60'
          : 'hover:bg-app active:bg-app',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {loading ? (
        <>
          <Loader2
            className="h-4 w-4 shrink-0 animate-spin motion-reduce:animate-none"
            aria-hidden="true"
          />
          <span>{loadingLabel}</span>
        </>
      ) : (
        children
      )}
    </button>
  );
}
