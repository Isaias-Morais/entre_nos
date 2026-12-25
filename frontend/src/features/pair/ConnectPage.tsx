import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import {
  Check,
  Copy,
  Hourglass,
  RefreshCw,
  Share2,
  Shield,
  Users,
} from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import {
  apiClient,
  createIdempotencyKey,
  getApiErrorMessage,
  isApiError,
  useAuthSession,
  type HomeResponse,
  type InviteSummary,
} from '@/shared/api';
import { useServerClock } from '@/shared/clock';
import { useOnlineStatus } from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  PrimaryButton,
  SecondaryButton,
  StatusBanner,
} from '@/shared/ui';
import { cancelInvite, createInvite, getCurrentInvite } from './api';

async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (
      navigator.clipboard &&
      typeof navigator.clipboard.writeText === 'function'
    ) {
      await navigator.clipboard.writeText(text);
      return true;
    }
    const helper = document.createElement('textarea');
    helper.value = text;
    helper.setAttribute('readonly', 'true');
    helper.className = 'sr-only';
    document.body.appendChild(helper);
    helper.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(helper);
    return ok;
  } catch {
    return false;
  }
}

export function ConnectPage() {
  const navigate = useNavigate();
  const isOnline = useOnlineStatus();
  const { user } = useAuthSession();
  const { announce } = useLiveAnnouncer();

  useDocumentTitle('Conectar — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('connect');

  const { syncServerTime, getCountdown } = useServerClock(null, 60_000);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [pendingInvite, setPendingInvite] = useState<InviteSummary | null>(null);
  /* URL com token mantida SOMENTE em memória imediatamente após criar convite. */
  const [createdInviteUrl, setCreatedInviteUrl] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [copied, setCopied] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const createKeyRef = useRef<string | null>(null);
  const copiedTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copiedTimerRef.current !== null) {
        window.clearTimeout(copiedTimerRef.current);
      }
    };
  }, []);

  const loadState = useCallback(
    async (silent = false) => {
      if (!isOnline) {
        setLoading(false);
        return;
      }
      if (silent) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setActionError(null);
      try {
        const home = await apiClient.get<HomeResponse>('/api/v1/home');
        syncServerTime(home.server_now_utc);
        if (home.state === 'active') {
          setCreatedInviteUrl(null);
          navigate('/', { replace: true });
          return;
        }

        const current = await getCurrentInvite();
        syncServerTime(current.server_now_utc);
        setPendingInvite(current.invite);
        if (!current.invite) {
          setCreatedInviteUrl(null);
        }
      } catch (error) {
        setActionError(getApiErrorMessage(error));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [isOnline, navigate, syncServerTime],
  );

  useEffect(() => {
    void loadState(false);
  }, [loadState]);

  useEffect(() => {
    const handleVisibility = () => {
      if (document.visibilityState === 'visible' && isOnline) {
        void loadState(true);
      }
    };
    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, [isOnline, loadState]);

  const handleGenerateInvite = async () => {
    if (generating || !isOnline) return;
    setActionError(null);
    setCopyFailed(false);
    setCopied(false);

    if (!createKeyRef.current) {
      createKeyRef.current = createIdempotencyKey();
    }

    setGenerating(true);
    try {
      const response = await createInvite(createKeyRef.current);
      createKeyRef.current = null;
      syncServerTime(response.server_now_utc);

      const safeUrl =
        response.invite_url && response.invite_url.includes('/convite#')
          ? response.invite_url
          : null;

      setCreatedInviteUrl(safeUrl);
      setPendingInvite({
        invite_id: response.invite_id,
        status: 'PENDING',
        created_at_utc: response.server_now_utc,
        expires_at_utc: response.expires_at_utc,
      });
      announce(
        safeUrl
          ? 'Link de convite criado. Copie ou compartilhe com sua pessoa.'
          : 'Convite criado. Atualize para ver os detalhes.',
        'polite',
      );
    } catch (error) {
      if (isApiError(error) && error.code === 'ALREADY_PAIRED') {
        navigate('/', { replace: true });
        return;
      }
      if (isApiError(error) && !error.isNetworkError) {
        createKeyRef.current = null;
      }
      const message = getApiErrorMessage(error);
      setActionError(message);
      announce(message, 'assertive');
    } finally {
      setGenerating(false);
    }
  };

  const handleCancelInvite = async () => {
    if (!pendingInvite || cancelling || !isOnline) return;
    setActionError(null);
    setCancelling(true);
    try {
      await cancelInvite(pendingInvite.invite_id);
      setPendingInvite(null);
      setCreatedInviteUrl(null);
      setCopied(false);
      setCopyFailed(false);
      createKeyRef.current = null;
      announce('Convite cancelado.', 'polite');
    } catch (error) {
      const message = getApiErrorMessage(error);
      setActionError(message);
      announce(message, 'assertive');
    } finally {
      setCancelling(false);
    }
  };

  const handleCopyInvite = async () => {
    if (!createdInviteUrl) return;
    const ok = await copyTextToClipboard(createdInviteUrl);
    if (ok) {
      setCopied(true);
      setCopyFailed(false);
      announce('Link de convite copiado.', 'polite');
      if (copiedTimerRef.current !== null) {
        window.clearTimeout(copiedTimerRef.current);
      }
      copiedTimerRef.current = window.setTimeout(() => {
        setCopied(false);
        copiedTimerRef.current = null;
      }, 3_000);
    } else {
      setCopyFailed(true);
      announce(
        'Não foi possível copiar automaticamente. Selecione e copie o link manualmente.',
        'assertive',
      );
    }
  };

  const handleShareInvite = async () => {
    if (!createdInviteUrl) return;
    if (typeof navigator.share === 'function') {
      try {
        await navigator.share({
          title: 'Entre Nós',
          text: 'Convite para nos conectarmos no Entre Nós (válido por 24 h e uso único):',
          url: createdInviteUrl,
        });
        return;
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return;
        }
      }
    }
    await handleCopyInvite();
  };

  const countdown = pendingInvite
    ? getCountdown(pendingInvite.expires_at_utc)
    : null;

  const formattedExpiryRemaining = countdown
    ? countdown.isPast
      ? 'expirado'
      : `${countdown.days * 24 + countdown.hours}h ${String(countdown.minutes).padStart(2, '0')}min`
    : 'até 24 h';

  const canUseWebShare =
    typeof navigator !== 'undefined' && typeof navigator.share === 'function';

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · Mostrando o último estado conhecido."
            />
          ) : refreshing ? (
            <StatusBanner
              variant="syncing"
              message="Atualizando informações…"
            />
          ) : (
            <StatusBanner variant="online" message="Sincronizado agora" />
          )}
          <ColdStartNotice />
        </div>
      }
      header={
        <div className="flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-sm text-secondary truncate">
              Olá{user?.display_name ? `, ${user.display_name}` : ''}
            </p>
          </div>
          <Link
            to="/privacidade"
            className="min-h-11 inline-flex items-center gap-1.5 rounded-xl border border-input bg-surface px-3 text-sm font-medium text-primary hover:bg-app"
          >
            <Shield className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Privacidade</span>
          </Link>
        </div>
      }
    >
      <div className="flex flex-1 flex-col gap-4 py-2">
        <Card className="text-center space-y-4">
          <div
            className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-app text-accent-primary"
            aria-hidden="true"
          >
            <Users className="h-7 w-7" />
          </div>

          <div className="space-y-1.5">
            <h1
              ref={headingRef}
              className="text-xl font-semibold text-primary"
            >
              Ainda não conectados
            </h1>
            <p className="text-sm leading-relaxed text-secondary">
              Gere um link exclusivo para convidar sua pessoa. Vale por 24 h e
              uso único.
            </p>
          </div>

          {loading ? (
            <div className="rounded-xl bg-app p-4 text-sm text-secondary">
              Verificando status do convite…
            </div>
          ) : !pendingInvite ? (
            <PrimaryButton
              onClick={() => void handleGenerateInvite()}
              loading={generating}
              loadingLabel="Gerando link…"
              offline={!isOnline}
            >
              Gerar link de convite
            </PrimaryButton>
          ) : null}
        </Card>

        {pendingInvite ? (
          <Card variant="info" className="space-y-3">
            <div className="flex items-start gap-2.5">
              <Hourglass className="h-5 w-5 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="min-w-0 space-y-1">
                <p className="text-sm font-semibold leading-snug tabular-nums">
                  Aguardando aceite · expira em {formattedExpiryRemaining}
                </p>
                {createdInviteUrl ? (
                  <p className="text-xs leading-relaxed">
                    Por segurança, o link completo só aparece agora logo após
                    gerar. Envie para sua pessoa antes de sair desta tela.
                  </p>
                ) : (
                  <p className="text-xs leading-relaxed">
                    Você já tem um convite pendente. Por segurança, o link
                    completo não fica salvo após recarregar. Se precisar,
                    cancele e gere um novo.
                  </p>
                )}
              </div>
            </div>

            {createdInviteUrl ? (
              <div className="space-y-2.5">
                <div className="rounded-xl border border-input bg-surface px-3 py-2.5 text-left">
                  <p className="break-all font-mono text-xs text-primary select-all">
                    {createdInviteUrl}
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                  {canUseWebShare ? (
                    <PrimaryButton
                      onClick={() => void handleShareInvite()}
                      offline={!isOnline}
                    >
                      <Share2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>Compartilhar</span>
                    </PrimaryButton>
                  ) : null}
                  <SecondaryButton onClick={() => void handleCopyInvite()}>
                    {copied ? (
                      <>
                        <Check className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>Link copiado</span>
                      </>
                    ) : (
                      <>
                        <Copy className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>Copiar link</span>
                      </>
                    )}
                  </SecondaryButton>
                </div>

                {copyFailed ? (
                  <p role="alert" className="text-xs font-medium text-danger-text">
                    Não foi possível copiar automaticamente. Selecione o link
                    acima para copiar manualmente.
                  </p>
                ) : null}
              </div>
            ) : null}

            <div className="flex flex-col gap-2 pt-1">
              <SecondaryButton
                onClick={() => void loadState(true)}
                loading={refreshing}
                loadingLabel="Verificando…"
                disabled={!isOnline}
              >
                <RefreshCw className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Atualizar status</span>
              </SecondaryButton>

              <SecondaryButton
                onClick={() => void handleCancelInvite()}
                loading={cancelling}
                loadingLabel="Cancelando…"
                disabled={!isOnline}
              >
                Cancelar convite
              </SecondaryButton>
            </div>
          </Card>
        ) : null}

        {actionError ? (
          <div
            role="alert"
            aria-live="assertive"
            className="rounded-xl border border-subtle bg-danger-bg px-3 py-2.5 text-sm font-medium text-danger-text"
          >
            {actionError}
          </div>
        ) : null}
      </div>
    </AppShell>
  );
}
