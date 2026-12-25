import {
  useCallback,
  useEffect,
  useRef,
  type ButtonHTMLAttributes,
  type MouseEvent,
  type ReactNode,
} from 'react';
import { Loader2, WifiOff } from 'lucide-react';

export interface PrimaryButtonProps
  extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> {
  children: ReactNode;
  loading?: boolean;
  loadingLabel?: string;
  offline?: boolean;
  offlineLabel?: string;
  variant?: 'accent' | 'danger';
  fullWidth?: boolean;
}

const VARIANT_CLASSES = {
  accent:
    'bg-accent-primary text-on-accent hover:bg-accent-primary-hover active:bg-accent-primary-hover',
  danger:
    'bg-danger-solid text-on-danger-solid hover:opacity-90 active:opacity-90',
};

export function PrimaryButton({
  children,
  loading = false,
  loadingLabel = 'Enviando…',
  offline = false,
  offlineLabel = 'Requer internet',
  variant = 'accent',
  fullWidth = true,
  disabled = false,
  onClick,
  className = '',
  type = 'button',
  ...rest
}: PrimaryButtonProps) {
  const lockedRef = useRef(false);
  const unlockTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (unlockTimerRef.current !== null) {
        window.clearTimeout(unlockTimerRef.current);
      }
    };
  }, []);

  const isDisabled = disabled || loading || offline;

  const handleClick = useCallback(
    (event: MouseEvent<HTMLButtonElement>) => {
      if (isDisabled || lockedRef.current) {
        event.preventDefault();
        return;
      }
      lockedRef.current = true;
      if (unlockTimerRef.current !== null) {
        window.clearTimeout(unlockTimerRef.current);
      }
      unlockTimerRef.current = window.setTimeout(() => {
        lockedRef.current = false;
        unlockTimerRef.current = null;
      }, 150);
      onClick?.(event);
    },
    [isDisabled, onClick],
  );

  return (
    <button
      {...rest}
      type={type}
      disabled={isDisabled}
      aria-busy={loading || undefined}
      onClick={handleClick}
      className={[
        'min-h-12 min-w-11 inline-flex items-center justify-center gap-2 rounded-xl px-4 py-3 text-base font-semibold transition-colors motion-reduce:transition-none',
        fullWidth ? 'w-full' : '',
        isDisabled
          ? 'cursor-not-allowed opacity-70 bg-offline-bg text-offline-text border border-input'
          : VARIANT_CLASSES[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {offline ? (
        <>
          <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{offlineLabel}</span>
        </>
      ) : loading ? (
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
