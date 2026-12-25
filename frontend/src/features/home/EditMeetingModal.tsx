import {
  useEffect,
  useId,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react';
import { AlertTriangle, Trash2, X } from 'lucide-react';
import {
  createIdempotencyKey,
  getApiErrorMessage,
  isApiError,
  type PlannedMeetingResponse,
} from '@/shared/api';
import {
  formatUtcDateTime,
  getLocalTimeZone,
  isValidTimeZone,
} from '@/shared/clock';
import { Card, PrimaryButton, SecondaryButton } from '@/shared/ui';
import { deletePlannedMeeting, getHome, putPlannedMeeting } from './api';
import { formatToDateTimeLocalValue, HOME_TIMEZONE_OPTIONS } from './timezones';

export interface EditMeetingModalProps {
  open: boolean;
  onClose: () => void;
  currentMeeting: PlannedMeetingResponse | null;
  defaultTimeZone?: string | null;
  isOffline: boolean;
  onSaved: (meeting: PlannedMeetingResponse) => void;
  onConflictResolved?: () => void;
}

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function EditMeetingModal({
  open,
  onClose,
  currentMeeting,
  defaultTimeZone,
  isOffline,
  onSaved,
  onConflictResolved,
}: EditMeetingModalProps) {
  const initialTz =
    (currentMeeting?.timezone_iana &&
    isValidTimeZone(currentMeeting.timezone_iana)
      ? currentMeeting.timezone_iana
      : null) ??
    (defaultTimeZone && isValidTimeZone(defaultTimeZone)
      ? defaultTimeZone
      : null) ??
    getLocalTimeZone();

  const [localDateTime, setLocalDateTime] = useState('');
  const [timeZone, setTimeZone] = useState(initialTz);
  const [expectedVersion, setExpectedVersion] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [confirmRemove, setConfirmRemove] = useState(false);
  const [conflictMeeting, setConflictMeeting] =
    useState<PlannedMeetingResponse | null>(null);

  const saveIdempotencyKeyRef = useRef<string | null>(null);
  const removeIdempotencyKeyRef = useRef<string | null>(null);
  const lastPayloadSignatureRef = useRef<string>('');
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);

  const titleId = useId();
  const dateInputId = useId();
  const tzSelectId = useId();

  useEffect(() => {
    if (!open) {
      setError(null);
      setConflictMeeting(null);
      setConfirmRemove(false);
      saveIdempotencyKeyRef.current = null;
      removeIdempotencyKeyRef.current = null;
      lastPayloadSignatureRef.current = '';
      return;
    }

    const resolvedTz =
      (currentMeeting?.timezone_iana &&
      isValidTimeZone(currentMeeting.timezone_iana)
        ? currentMeeting.timezone_iana
        : null) ??
      (defaultTimeZone && isValidTimeZone(defaultTimeZone)
        ? defaultTimeZone
        : null) ??
      getLocalTimeZone();

    setTimeZone(resolvedTz);
    setLocalDateTime(
      formatToDateTimeLocalValue(currentMeeting?.scheduled_for_utc, resolvedTz),
    );
    setExpectedVersion(currentMeeting?.version ?? 0);
    setError(null);
    setConflictMeeting(null);
    setConfirmRemove(false);
    saveIdempotencyKeyRef.current = null;
    removeIdempotencyKeyRef.current = null;
    lastPayloadSignatureRef.current = '';

    previouslyFocusedRef.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;

    const timer = window.setTimeout(() => {
      const dialog = dialogRef.current;
      if (!dialog) return;
      const firstInput = dialog.querySelector<HTMLElement>('input, select, button');
      (firstInput ?? dialog).focus();
    }, 0);

    return () => {
      window.clearTimeout(timer);
      previouslyFocusedRef.current?.focus();
    };
  }, [open, currentMeeting, defaultTimeZone]);

  if (!open) return null;

  const isBusy = submitting || removing;
  const hasExistingDate = Boolean(currentMeeting?.scheduled_for_utc);

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      if (isBusy) return;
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

  const timezoneList = HOME_TIMEZONE_OPTIONS.some((opt) => opt.value === timeZone)
    ? HOME_TIMEZONE_OPTIONS
    : [{ value: timeZone, label: `${timeZone} (atual)` }, ...HOME_TIMEZONE_OPTIONS];

  const executeSave = async (versionOverride?: number) => {
    const trimmedDate = localDateTime.trim();
    if (!trimmedDate) {
      setError('Escolha a data e o horário do próximo encontro.');
      return;
    }
    if (!isValidTimeZone(timeZone)) {
      setError('Escolha um fuso horário válido.');
      return;
    }

    const versionToSend = versionOverride ?? expectedVersion;
    const signature = `${trimmedDate}|${timeZone}|${versionToSend}`;
    if (
      !saveIdempotencyKeyRef.current ||
      lastPayloadSignatureRef.current !== signature
    ) {
      saveIdempotencyKeyRef.current = createIdempotencyKey();
      lastPayloadSignatureRef.current = signature;
    }

    setSubmitting(true);
    setError(null);
    try {
      const updated = await putPlannedMeeting(
        {
          scheduled_for_local: trimmedDate,
          timezone_iana: timeZone,
          version: versionToSend,
        },
        saveIdempotencyKeyRef.current,
      );
      setConflictMeeting(null);
      saveIdempotencyKeyRef.current = null;
      onSaved(updated);
      onClose();
    } catch (err) {
      if (isApiError(err) && err.code === 'MEETING_VERSION_CONFLICT') {
        try {
          const latestHome = await getHome();
          if (latestHome.planned_meeting) {
            setConflictMeeting(latestHome.planned_meeting);
            setExpectedVersion(latestHome.planned_meeting.version);
          } else {
            setExpectedVersion(0);
          }
        } catch {
          // Mantém mensagem de conflito mesmo se o refresh falhar.
        }
        saveIdempotencyKeyRef.current = null;
        setError(null);
        return;
      }
      setError(getApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void executeSave();
  };

  const handleKeepPartnerVersion = () => {
    if (conflictMeeting) {
      onSaved(conflictMeeting);
    }
    onConflictResolved?.();
    onClose();
  };

  const handleRemoveDate = async () => {
    const versionToDelete = conflictMeeting?.version ?? currentMeeting?.version;
    if (!versionToDelete || versionToDelete < 1) {
      setError('Não há uma data salva para remover.');
      return;
    }

    if (!removeIdempotencyKeyRef.current) {
      removeIdempotencyKeyRef.current = createIdempotencyKey();
    }

    setRemoving(true);
    setError(null);
    try {
      const cleared = await deletePlannedMeeting(
        versionToDelete,
        removeIdempotencyKeyRef.current,
      );
      removeIdempotencyKeyRef.current = null;
      onSaved(cleared);
      onClose();
    } catch (err) {
      if (isApiError(err) && err.code === 'MEETING_VERSION_CONFLICT') {
        try {
          const latestHome = await getHome();
          if (latestHome.planned_meeting) {
            setConflictMeeting(latestHome.planned_meeting);
            setExpectedVersion(latestHome.planned_meeting.version);
          }
        } catch {
          // Ignora erro secundário.
        }
        removeIdempotencyKeyRef.current = null;
        setConfirmRemove(false);
        return;
      }
      setError(getApiErrorMessage(err));
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/55 p-4 pb-safe"
      onClick={(event) => {
        if (event.target === event.currentTarget && !isBusy) {
          onClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="w-full max-w-app rounded-2xl border border-subtle bg-surface p-5 text-primary shadow-card max-h-[90dvh] overflow-y-auto"
      >
        <div className="flex items-start justify-between gap-2 mb-4">
          <div>
            <h2
              id={titleId}
              className="text-lg font-semibold leading-snug text-primary"
            >
              {hasExistingDate ? 'Editar próxima data' : 'Marcar próximo encontro'}
            </h2>
            <p className="mt-1 text-sm text-secondary">
              Os dois veem o horário convertido para o próprio fuso.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isBusy}
            aria-label="Fechar"
            className="min-h-11 min-w-11 -mr-2 -mt-2 inline-flex items-center justify-center rounded-xl text-secondary hover:bg-app hover:text-primary"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {conflictMeeting ? (
          <Card variant="warning" className="mb-4 space-y-2.5">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Seu par acabou de atualizar esta data</span>
            </div>
            <p className="text-sm leading-relaxed">
              {conflictMeeting.scheduled_for_utc
                ? `Versão atual: ${formatUtcDateTime(conflictMeeting.scheduled_for_utc, {
                    timeZone: getLocalTimeZone(),
                  })} (${conflictMeeting.updated_by_label ?? 'Parceiro anterior'}).`
                : 'A próxima data foi removida pela outra pessoa.'}
            </p>
            <div className="flex flex-col gap-2 pt-1">
              <SecondaryButton
                onClick={handleKeepPartnerVersion}
                disabled={isBusy}
              >
                Manter do par
              </SecondaryButton>
              <PrimaryButton
                loading={submitting}
                offline={isOffline}
                onClick={() => void executeSave(conflictMeeting.version)}
              >
                Salvar minha alteração
              </PrimaryButton>
            </div>
          </Card>
        ) : null}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label
              htmlFor={dateInputId}
              className="block text-sm font-medium text-primary"
            >
              Data e horário
            </label>
            <input
              id={dateInputId}
              type="datetime-local"
              value={localDateTime}
              onChange={(event) => {
                setLocalDateTime(event.target.value);
                if (error) setError(null);
              }}
              disabled={isBusy}
              required
              className="min-h-11 w-full rounded-xl border border-input bg-surface px-3 py-2.5 text-base text-primary tabular-nums"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor={tzSelectId}
              className="block text-sm font-medium text-primary"
            >
              Fuso horário do encontro
            </label>
            <select
              id={tzSelectId}
              value={timeZone}
              onChange={(event) => setTimeZone(event.target.value)}
              disabled={isBusy}
              className="min-h-11 w-full rounded-xl border border-input bg-surface px-3 py-2.5 text-base text-primary"
            >
              {timezoneList.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          {error ? (
            <div
              role="alert"
              className="rounded-xl bg-danger-bg px-3 py-2 text-sm font-medium text-danger-text"
            >
              {error}
            </div>
          ) : null}

          <div className="flex flex-col gap-2 pt-1">
            <PrimaryButton
              type="submit"
              loading={submitting}
              loadingLabel="Salvando…"
              offline={isOffline}
              offlineLabel="Requer internet"
            >
              Salvar data
            </PrimaryButton>
            <SecondaryButton onClick={onClose} disabled={isBusy}>
              Cancelar
            </SecondaryButton>
          </div>
        </form>

        {hasExistingDate ? (
          <div className="mt-5 pt-4 border-t border-subtle">
            {confirmRemove ? (
              <div className="space-y-2">
                <p className="text-sm text-secondary">
                  Remover a próxima data marcada? Nenhum encontro do histórico é
                  apagado.
                </p>
                <div className="flex gap-2">
                  <SecondaryButton
                    onClick={() => setConfirmRemove(false)}
                    disabled={isBusy}
                  >
                    Voltar
                  </SecondaryButton>
                  <PrimaryButton
                    variant="danger"
                    loading={removing}
                    loadingLabel="Removendo…"
                    offline={isOffline}
                    onClick={() => void handleRemoveDate()}
                  >
                    Confirmar remoção
                  </PrimaryButton>
                </div>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmRemove(true)}
                disabled={isBusy || isOffline}
                className="min-h-11 w-full inline-flex items-center justify-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-danger-text hover:bg-danger-bg disabled:opacity-60 disabled:cursor-not-allowed transition-colors motion-reduce:transition-none"
              >
                <Trash2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Remover data</span>
              </button>
            )}
          </div>
        ) : null}
      </div>
    </div>
  );
}
