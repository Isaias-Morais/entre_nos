import { useCallback, useEffect, useId, useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Heart, Send, X } from 'lucide-react';
import { useLiveAnnouncer } from '@/shared/a11y';
import { getApiErrorMessage } from '@/shared/api';
import {
  clearLastLocalNote,
  readLastLocalNote,
  type LocalAffectionNote,
} from '@/shared/pwa';
import { Card, SecondaryButton } from '@/shared/ui';
import { getPushStatus, sendAffection } from './api';

const QUICK_AFFECTION_MESSAGES = [
  'Pensei em você',
  'Tô com saudade',
  'Boa noite',
  'Te amo',
] as const;

const MAX_MESSAGE_LEN = 140;

export interface AffectionCardProps {
  partnerDisplayName: string | null;
  isOffline: boolean;
  localTimeZone: string;
  formatTimeOnly: (
    isoUtc: string | null | undefined,
    timeZone?: string | null,
  ) => string;
}

export function AffectionCard({
  partnerDisplayName,
  isOffline,
  localTimeZone,
  formatTimeOnly,
}: AffectionCardProps) {
  const { announcePolite } = useLiveAnnouncer();
  const inputId = useId();

  const [lastNote, setLastNote] = useState<LocalAffectionNote | null>(null);
  const [composerOpen, setComposerOpen] = useState(false);
  const [message, setMessage] = useState('');
  const [sending, setSending] = useState(false);
  const [feedback, setFeedback] = useState<{
    tone: 'success' | 'warning' | 'error';
    text: string;
  } | null>(null);

  const pushStatusQuery = useQuery({
    queryKey: ['push-status'],
    queryFn: ({ signal }) => getPushStatus(signal),
    enabled: !isOffline,
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });

  const refreshLocalNote = useCallback(async () => {
    const note = await readLastLocalNote();
    setLastNote(note);
  }, []);

  useEffect(() => {
    void refreshLocalNote();

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        void refreshLocalNote();
      }
    };
    const handleSwMessage = (event: MessageEvent) => {
      if (event.data && event.data.type === 'LAST_NOTE_UPDATED') {
        void refreshLocalNote();
      }
    };

    document.addEventListener('visibilitychange', handleVisibility);
    if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
      navigator.serviceWorker.addEventListener('message', handleSwMessage);
    }
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
      if (typeof navigator !== 'undefined' && 'serviceWorker' in navigator) {
        navigator.serviceWorker.removeEventListener('message', handleSwMessage);
      }
    };
  }, [refreshLocalNote]);

  const handleDismissNote = async () => {
    await clearLastLocalNote();
    setLastNote(null);
    announcePolite('Carinho dispensado.');
  };

  const handleSend = async (rawText: string) => {
    const trimmed = rawText.trim();
    if (!trimmed || trimmed.length > MAX_MESSAGE_LEN) {
      setFeedback({
        tone: 'error',
        text: `Escreva entre 1 e ${MAX_MESSAGE_LEN} caracteres.`,
      });
      return;
    }

    setSending(true);
    setFeedback(null);
    try {
      const result = await sendAffection({ message: trimmed });
      if (result.sent) {
        setMessage('');
        setFeedback({
          tone: 'success',
          text: 'Carinho enviado! Sem gravar no servidor.',
        });
        announcePolite('Carinho enviado.');
      } else if (!result.partner_has_push) {
        setFeedback({
          tone: 'warning',
          text: `${partnerDisplayName ?? 'Seu par'} ainda não ativou notificações em Privacidade.`,
        });
      } else {
        setFeedback({
          tone: 'warning',
          text: 'Não foi possível entregar agora. Tente novamente em instantes.',
        });
      }
      void pushStatusQuery.refetch();
    } catch (err) {
      setFeedback({
        tone: 'error',
        text: getApiErrorMessage(err),
      });
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void handleSend(message);
  };

  const pushEnabled = pushStatusQuery.data?.enabled ?? false;
  const partnerHasPush = pushStatusQuery.data?.partner_has_push ?? false;

  return (
    <div className="flex flex-col gap-3">
      {lastNote ? (
        <Card variant="info" className="space-y-2">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-semibold">
              <Heart className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                Carinho de {lastNote.from} ·{' '}
                {formatTimeOnly(lastNote.sent_at_utc, localTimeZone)}
              </span>
            </div>
            <button
              type="button"
              onClick={() => void handleDismissNote()}
              aria-label="Dispensar carinho"
              className="min-h-11 min-w-11 -mr-2 -mt-2 inline-flex items-center justify-center rounded-xl hover:opacity-75 transition-opacity motion-reduce:transition-none"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
          <p className="text-base font-medium leading-relaxed break-words">
            {lastNote.text}
          </p>
          <p className="text-xs opacity-85">Salvo apenas neste aparelho.</p>
        </Card>
      ) : null}

      <Card className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            <Heart
              className="h-4 w-4 shrink-0 text-accent-primary"
              aria-hidden="true"
            />
            <h2 className="text-sm font-semibold text-primary">
              Mandar um carinho
            </h2>
          </div>
          <button
            type="button"
            onClick={() => {
              setComposerOpen((prev) => !prev);
              setFeedback(null);
            }}
            aria-expanded={composerOpen}
            className="min-h-11 px-3 rounded-xl text-sm font-medium text-accent-primary hover:bg-app transition-colors motion-reduce:transition-none"
          >
            {composerOpen ? 'Fechar' : 'Escrever'}
          </button>
        </div>

        <p className="text-xs leading-relaxed text-secondary">
          Mensagem instantânea por notificação — não ocupa espaço no banco.
        </p>

        {!isOffline && pushStatusQuery.isSuccess && !pushEnabled ? (
          <p className="text-xs text-secondary">
            Notificações push ainda não foram ativadas no servidor.
          </p>
        ) : null}

        {!isOffline &&
        pushStatusQuery.isSuccess &&
        pushEnabled &&
        !partnerHasPush ? (
          <p className="text-xs text-warning-text">
            {partnerDisplayName ?? 'Seu par'} ainda não ativou notificações em
            Privacidade.
          </p>
        ) : null}

        {composerOpen ? (
          <div className="space-y-3 pt-1">
            <div className="flex flex-wrap gap-2">
              {QUICK_AFFECTION_MESSAGES.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  disabled={sending || isOffline || !pushEnabled}
                  onClick={() => void handleSend(preset)}
                  className="min-h-11 rounded-xl border border-input bg-surface px-3 text-sm font-medium text-primary hover:bg-app disabled:opacity-60 transition-colors motion-reduce:transition-none"
                >
                  {preset}
                </button>
              ))}
            </div>

            <form onSubmit={handleSubmit} className="space-y-2">
              <label htmlFor={inputId} className="sr-only">
                Mensagem curta
              </label>
              <input
                id={inputId}
                type="text"
                maxLength={MAX_MESSAGE_LEN}
                value={message}
                disabled={sending || isOffline || !pushEnabled}
                onChange={(event) => {
                  setMessage(event.target.value);
                  if (feedback) setFeedback(null);
                }}
                placeholder="Ou escreva um recadinho curto…"
                className="min-h-11 w-full rounded-xl border border-input bg-surface px-3 py-2 text-base text-primary placeholder:text-secondary disabled:opacity-65"
              />
              <div className="flex items-center justify-between gap-2 text-xs text-secondary tabular-nums">
                <span>
                  {message.length}/{MAX_MESSAGE_LEN}
                </span>
              </div>
              <SecondaryButton
                type="submit"
                loading={sending}
                loadingLabel="Enviando…"
                disabled={isOffline || !pushEnabled || !message.trim()}
              >
                <Send className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{isOffline ? 'Requer internet' : 'Enviar carinho'}</span>
              </SecondaryButton>
            </form>
          </div>
        ) : null}

        {feedback ? (
          <p
            role={feedback.tone === 'error' ? 'alert' : 'status'}
            aria-live="polite"
            className={
              feedback.tone === 'success'
                ? 'text-xs font-medium text-success-text'
                : feedback.tone === 'warning'
                  ? 'text-xs font-medium text-warning-text'
                  : 'text-xs font-medium text-danger-text'
            }
          >
            {feedback.text}
          </p>
        ) : null}
      </Card>
    </div>
  );
}
