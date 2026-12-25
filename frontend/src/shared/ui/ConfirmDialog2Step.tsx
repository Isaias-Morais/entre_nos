import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from 'react';
import { FormField } from './FormField';
import { PrimaryButton } from './PrimaryButton';
import { SecondaryButton } from './SecondaryButton';

export interface ConfirmDialog2StepProps {
  open: boolean;
  onClose: () => void;
  title: string;
  summary: ReactNode;
  beforeConfirmSlot?: ReactNode;
  step1ContinueLabel?: string;
  step2Title?: string;
  step2Description?: ReactNode;
  confirmLabel: string;
  cancelLabel?: string;
  backLabel?: string;
  requirePassword?: boolean;
  passwordLabel?: string;
  tone?: 'warning' | 'danger';
  submitting?: boolean;
  offline?: boolean;
  error?: string | null;
  onConfirm: (currentPassword: string) => void | Promise<void>;
}

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function ConfirmDialog2Step({
  open,
  onClose,
  title,
  summary,
  beforeConfirmSlot,
  step1ContinueLabel = 'Continuar',
  step2Title,
  step2Description,
  confirmLabel,
  cancelLabel = 'Cancelar',
  backLabel = 'Voltar',
  requirePassword = false,
  passwordLabel = 'Digite sua senha atual para confirmar',
  tone = 'danger',
  submitting = false,
  offline = false,
  error = null,
  onConfirm,
}: ConfirmDialog2StepProps) {
  const [step, setStep] = useState<1 | 2>(1);
  const [password, setPassword] = useState('');
  const [localError, setLocalError] = useState<string | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    if (!open) {
      setStep(1);
      setPassword('');
      setLocalError(null);
      return;
    }

    previouslyFocusedRef.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;

    const focusTimer = window.setTimeout(() => {
      const dialog = dialogRef.current;
      if (!dialog) return;
      const focusable = dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
      const first = focusable[0];
      if (first) {
        first.focus();
      } else {
        dialog.focus();
      }
    }, 0);

    return () => {
      window.clearTimeout(focusTimer);
      previouslyFocusedRef.current?.focus();
    };
  }, [open]);

  if (!open) return null;

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      if (submitting) return;
      event.preventDefault();
      onClose();
      return;
    }

    if (event.key !== 'Tab') return;
    const dialog = dialogRef.current;
    if (!dialog) return;

    const focusable = Array.from(
      dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
    );
    if (focusable.length === 0) return;

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (!first || !last) return;

    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const handleFinalConfirm = () => {
    if (requirePassword && password.length === 0) {
      setLocalError('Informe sua senha atual para continuar.');
      return;
    }
    setLocalError(null);
    void onConfirm(password);
  };

  const displayedError = localError ?? error;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/55 p-4 pb-safe"
      onClick={(event) => {
        if (event.target === event.currentTarget && !submitting) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="w-full max-w-app rounded-2xl border border-subtle bg-surface p-5 text-primary shadow-card"
      >
        {step === 1 ? (
          <div className="space-y-4">
            <div>
              <h2
                id={titleId}
                className="text-lg font-semibold leading-snug text-primary"
              >
                {title}
              </h2>
              <div
                id={descriptionId}
                className="mt-2 space-y-2 text-sm leading-relaxed text-secondary"
              >
                {summary}
              </div>
            </div>

            {beforeConfirmSlot ? <div>{beforeConfirmSlot}</div> : null}

            <div className="flex flex-col gap-2 pt-1">
              <SecondaryButton onClick={onClose} disabled={submitting}>
                {cancelLabel}
              </SecondaryButton>
              <PrimaryButton
                variant={tone === 'danger' ? 'danger' : 'accent'}
                onClick={() => {
                  setLocalError(null);
                  setStep(2);
                }}
                disabled={submitting}
              >
                {step1ContinueLabel}
              </PrimaryButton>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <div>
              <h2
                id={titleId}
                className="text-lg font-semibold leading-snug text-primary"
              >
                {step2Title ?? title}
              </h2>
              {step2Description ? (
                <div
                  id={descriptionId}
                  className="mt-2 space-y-2 text-sm leading-relaxed text-secondary"
                >
                  {step2Description}
                </div>
              ) : (
                <p id={descriptionId} className="mt-2 text-sm text-secondary">
                  Confirme para concluir esta ação.
                </p>
              )}
            </div>

            {requirePassword ? (
              <FormField
                label={passwordLabel}
                type="password"
                autoComplete="current-password"
                enablePasswordToggle
                value={password}
                onChange={(event) => {
                  setPassword(event.target.value);
                  if (localError) setLocalError(null);
                }}
                disabled={submitting}
                error={displayedError}
              />
            ) : displayedError ? (
              <div
                role="alert"
                className="rounded-xl bg-danger-bg px-3 py-2 text-sm font-medium text-danger-text"
              >
                {displayedError}
              </div>
            ) : null}

            <div className="flex flex-col gap-2 pt-1">
              <SecondaryButton
                onClick={() => {
                  setLocalError(null);
                  setStep(1);
                }}
                disabled={submitting}
              >
                {backLabel}
              </SecondaryButton>
              <PrimaryButton
                variant={tone === 'danger' ? 'danger' : 'accent'}
                loading={submitting}
                offline={offline}
                onClick={handleFinalConfirm}
              >
                {confirmLabel}
              </PrimaryButton>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
