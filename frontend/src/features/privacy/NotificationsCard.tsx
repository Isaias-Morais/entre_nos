import { useEffect, useId, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, BellOff } from 'lucide-react';
import { useLiveAnnouncer } from '@/shared/a11y';
import { getApiErrorMessage } from '@/shared/api';
import {
  extractSubscriptionKeys,
  getCurrentPushSubscription,
  isIosDevice,
  isStandaloneDisplayMode,
  isWebPushSupported,
  subscribeBrowserPush,
  unsubscribeBrowserPush,
} from '@/shared/pwa';
import { Card, SecondaryButton } from '@/shared/ui';
import {
  getPushConfig,
  getPushStatusForPrivacy,
  removePushSubscription,
  savePushSubscription,
  updatePushPreferences,
} from './api';

export interface NotificationsCardProps {
  isOnline: boolean;
}

export function NotificationsCard({ isOnline }: NotificationsCardProps) {
  const queryClient = useQueryClient();
  const { announcePolite } = useLiveAnnouncer();
  const discreetCheckboxId = useId();

  const [hasBrowserSub, setHasBrowserSub] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{
    tone: 'success' | 'error';
    text: string;
  } | null>(null);

  const supported = isWebPushSupported();
  const needsIosInstall = isIosDevice() && !isStandaloneDisplayMode();

  const configQuery = useQuery({
    queryKey: ['push-config'],
    queryFn: ({ signal }) => getPushConfig(signal),
    enabled: isOnline,
    staleTime: 60_000,
    refetchOnWindowFocus: false,
  });

  const statusQuery = useQuery({
    queryKey: ['push-status'],
    queryFn: ({ signal }) => getPushStatusForPrivacy(signal),
    enabled: isOnline,
    staleTime: 15_000,
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    let active = true;
    void getCurrentPushSubscription().then((sub) => {
      if (active) setHasBrowserSub(Boolean(sub));
    });
    return () => {
      active = false;
    };
  }, []);

  const discreetMode = statusQuery.data?.discreet_mode ?? false;
  const serverEnabled = configQuery.data?.enabled ?? false;
  const vapidPublicKey = configQuery.data?.vapid_public_key ?? null;

  const handleEnable = async () => {
    if (!vapidPublicKey) return;
    setBusy(true);
    setFeedback(null);
    try {
      const keys = await subscribeBrowserPush(vapidPublicKey);
      await savePushSubscription({
        ...keys,
        discreet_mode: discreetMode,
      });
      setHasBrowserSub(true);
      setFeedback({
        tone: 'success',
        text: 'Notificações ativadas neste aparelho.',
      });
      announcePolite('Notificações ativadas neste aparelho.');
      await queryClient.invalidateQueries({ queryKey: ['push-status'] });
    } catch (err) {
      const message =
        err instanceof Error && err.name === 'Error'
          ? err.message
          : getApiErrorMessage(err);
      setFeedback({ tone: 'error', text: message });
    } finally {
      setBusy(false);
    }
  };

  const handleDisable = async () => {
    setBusy(true);
    setFeedback(null);
    try {
      const endpoint = await unsubscribeBrowserPush();
      await removePushSubscription(endpoint);
      setHasBrowserSub(false);
      setFeedback({
        tone: 'success',
        text: 'Notificações desativadas neste aparelho.',
      });
      announcePolite('Notificações desativadas neste aparelho.');
      await queryClient.invalidateQueries({ queryKey: ['push-status'] });
    } catch (err) {
      setFeedback({ tone: 'error', text: getApiErrorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  const handleToggleDiscreet = async (nextValue: boolean) => {
    setBusy(true);
    setFeedback(null);
    try {
      // Se ainda houver inscrição local fora de sincronia, aproveita para sincronizar.
      const sub = await getCurrentPushSubscription();
      if (sub) {
        const keys = extractSubscriptionKeys(sub);
        if (keys) {
          await savePushSubscription({ ...keys, discreet_mode: nextValue });
        } else {
          await updatePushPreferences(nextValue);
        }
      } else {
        await updatePushPreferences(nextValue);
      }
      setFeedback({
        tone: 'success',
        text: nextValue
          ? 'Modo discreto ativado na tela de bloqueio.'
          : 'Texto do carinho voltará a aparecer na notificação.',
      });
      await queryClient.invalidateQueries({ queryKey: ['push-status'] });
    } catch (err) {
      setFeedback({ tone: 'error', text: getApiErrorMessage(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="space-y-3">
      <div className="flex items-center gap-2">
        {hasBrowserSub ? (
          <Bell className="h-4 w-4 shrink-0 text-accent-primary" aria-hidden="true" />
        ) : (
          <BellOff
            className="h-4 w-4 shrink-0 text-secondary"
            aria-hidden="true"
          />
        )}
        <h2 className="text-base font-semibold text-primary">
          Notificações de carinho
        </h2>
      </div>

      <p className="text-sm leading-relaxed text-secondary">
        Receba recadinhos curtos direto no celular. Os textos não ficam salvos no
        banco de dados — apenas o endereço de notificação do aparelho é
        armazenado.
      </p>

      {needsIosInstall ? (
        <p className="text-xs leading-relaxed text-warning-text">
          No iPhone, adicione o Entre Nós à Tela de Início (Compartilhar →
          Adicionar à Tela de Início) para ativar notificações.
        </p>
      ) : null}

      {!supported && !needsIosInstall ? (
        <p className="text-xs text-secondary">
          Este navegador não oferece suporte a notificações push.
        </p>
      ) : null}

      {supported && isOnline && configQuery.isSuccess && !serverEnabled ? (
        <p className="text-xs text-secondary">
          As notificações push ainda não foram configuradas no servidor.
        </p>
      ) : null}

      {supported && serverEnabled ? (
        <div className="space-y-3">
          {hasBrowserSub ? (
            <label
              htmlFor={discreetCheckboxId}
              className="flex min-h-11 items-center gap-3 rounded-xl border border-input bg-surface px-3 py-2 text-sm text-primary cursor-pointer"
            >
              <input
                id={discreetCheckboxId}
                type="checkbox"
                checked={discreetMode}
                disabled={busy || !isOnline}
                onChange={(event) =>
                  void handleToggleDiscreet(event.target.checked)
                }
                className="h-4 w-4 shrink-0 accent-current"
              />
              <span>
                Modo discreto na tela de bloqueio (oculta o texto até abrir o
                app)
              </span>
            </label>
          ) : null}

          {hasBrowserSub ? (
            <SecondaryButton
              onClick={() => void handleDisable()}
              loading={busy}
              loadingLabel="Desativando…"
              disabled={!isOnline}
            >
              <BellOff className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {isOnline
                  ? 'Desativar notificações neste aparelho'
                  : 'Requer internet'}
              </span>
            </SecondaryButton>
          ) : (
            <SecondaryButton
              onClick={() => void handleEnable()}
              loading={busy}
              loadingLabel="Ativando…"
              disabled={!isOnline || !vapidPublicKey}
            >
              <Bell className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {isOnline ? 'Ativar notificações neste aparelho' : 'Requer internet'}
              </span>
            </SecondaryButton>
          )}
        </div>
      ) : null}

      {feedback ? (
        <p
          role={feedback.tone === 'error' ? 'alert' : 'status'}
          aria-live="polite"
          className={
            feedback.tone === 'success'
              ? 'text-xs font-medium text-success-text'
              : 'text-xs font-medium text-danger-text'
          }
        >
          {feedback.text}
        </p>
      ) : null}
    </Card>
  );
}
