import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router';
import { useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Camera,
  CheckCircle2,
  Clock,
  QrCode,
  ShieldAlert,
  Users,
  XCircle,
} from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import {
  createIdempotencyKey,
  extractRetryHint,
  getApiErrorMessage,
  isApiError,
  type ReunionConfirmResponse,
  type ReunionEvidenceType,
  type ReunionRole,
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
import {
  cancelReunionSession,
  confirmReunionSession,
  getActiveHomeForReunion,
  getReunionSessionStatus,
  startReunionSession,
} from './api';
import {
  computeQrRemainingSeconds,
  formatSessionCountdown,
  getReunionPollInterval,
} from './polling';
import { QrPresenterCard } from './QrPresenterCard';
import { QrScannerSheet } from './QrScannerSheet';
import { ReunionCelebrationCard } from './ReunionCelebrationCard';
import { ShortCodeInput } from './ShortCodeInput';

type PageLoadState = 'loading' | 'ready' | 'error';

const MAX_ATTEMPTS = 5;

function stripShortCode(raw: string): string {
  return raw.replace(/[^A-Za-z0-9]/g, '').toUpperCase().slice(0, 8);
}

export function ReunionPage() {
  useDocumentTitle('Reencontro — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('reunion');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isOnline = useOnlineStatus();
  const { announcePolite, announceAssertive } = useLiveAnnouncer();

  const [loadState, setLoadState] = useState<PageLoadState>('loading');
  const [pageError, setPageError] = useState<string | null>(null);
  const [partnerDisplayName, setPartnerDisplayName] = useState<string | null>(null);

  /* Estado da sessão — shortCode e qrPayload EXCLUSIVAMENTE em memória */
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [role, setRole] = useState<ReunionRole | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [closeReason, setCloseReason] = useState<string | null>(null);
  const [expiresAtUtc, setExpiresAtUtc] = useState<string | null>(null);
  const [qrPayload, setQrPayload] = useState<string | null>(null);
  const [qrVisualExpiresAtUtc, setQrVisualExpiresAtUtc] = useState<string | null>(null);
  const [shortCode, setShortCode] = useState<string | null>(null);
  const [attemptsRemaining, setAttemptsRemaining] = useState<number>(MAX_ATTEMPTS);

  /* Estado exclusivo da Pessoa B (também apenas em memória) */
  const [shortCodeInput, setShortCodeInput] = useState('');
  const [pendingQrPayload, setPendingQrPayload] = useState<string | null>(null);
  const [scannerOpen, setScannerOpen] = useState(false);
  const [qrRotatedNotice, setQrRotatedNotice] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  /* Ações em andamento */
  const [starting, setStarting] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [cancelling, setCancelling] = useState(false);

  /* Celebração após confirmação bilateral confirmada pelo servidor */
  const [celebration, setCelebration] = useState<ReunionConfirmResponse | null>(null);

  /* Visibilidade da aba para pausar polling */
  const [isDocumentHidden, setIsDocumentHidden] = useState<boolean>(() =>
    typeof document !== 'undefined' ? document.hidden : false,
  );
  const [consecutivePollErrors, setConsecutivePollErrors] = useState(0);
  const [pollTick, setPollTick] = useState(0);

  const shortCodeInputRef = useRef<HTMLInputElement>(null);
  const startIdempotencyKeyRef = useRef<string | null>(null);
  const confirmIdempotencyRef = useRef<{ signature: string; key: string } | null>(null);
  const lastAnnouncedQrRef = useRef<string | null>(null);
  const mountedRef = useRef(true);

  const { syncServerTime, getServerNowMs } = useServerClock(null, 1_000);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      startIdempotencyKeyRef.current = null;
      confirmIdempotencyRef.current = null;
      lastAnnouncedQrRef.current = null;
    };
  }, []);

  useEffect(() => {
    const handleVisibility = () => {
      setIsDocumentHidden(document.hidden);
    };
    document.addEventListener('visibilitychange', handleVisibility);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
    };
  }, []);

  const clearVolatileSecrets = useCallback(() => {
    setShortCode(null);
    setQrPayload(null);
    setPendingQrPayload(null);
    setShortCodeInput('');
    setScannerOpen(false);
    confirmIdempotencyRef.current = null;
    lastAnnouncedQrRef.current = null;
  }, []);

  const resetToIdle = useCallback(() => {
    clearVolatileSecrets();
    setSessionId(null);
    setRole(null);
    setStatus(null);
    setCloseReason(null);
    setExpiresAtUtc(null);
    setQrVisualExpiresAtUtc(null);
    setAttemptsRemaining(MAX_ATTEMPTS);
    setCelebration(null);
    setActionError(null);
    setQrRotatedNotice(false);
    setConsecutivePollErrors(0);
    setPollTick(0);
    startIdempotencyKeyRef.current = null;
  }, [clearVolatileSecrets]);

  const invalidatePairCaches = useCallback(() => {
    void queryClient.invalidateQueries({ queryKey: ['home'] });
    void queryClient.invalidateQueries({ queryKey: ['reunions'] });
  }, [queryClient]);

  const loadInitialState = useCallback(async () => {
    if (!navigator.onLine) {
      setLoadState('ready');
      return;
    }

    setLoadState('loading');
    setPageError(null);
    try {
      const home = await getActiveHomeForReunion();
      if (!mountedRef.current) return;

      syncServerTime(home.server_now_utc);

      if (home.state === 'unpaired') {
        navigate('/conectar', { replace: true });
        return;
      }

      setPartnerDisplayName(home.partner?.display_name ?? null);

      const openSession = home.open_reunion_session;
      if (openSession) {
        setSessionId(openSession.id);
        setRole(openSession.role);
        setStatus(openSession.status);
        setExpiresAtUtc(openSession.expires_at_utc);
        setAttemptsRemaining(openSession.attempts_remaining);
        setCloseReason(null);
        // Em reload (F5), shortCode permanece null por segurança.
        setShortCode(null);
        setQrPayload(null);
        setPendingQrPayload(null);

        try {
          const detail = await getReunionSessionStatus(openSession.id);
          if (!mountedRef.current) return;
          syncServerTime(detail.server_now_utc);
          setRole(detail.role);
          setStatus(detail.status);
          setCloseReason(detail.close_reason);
          setExpiresAtUtc(detail.expires_at_utc);
          setAttemptsRemaining(detail.attempts_remaining);
          if (detail.role === 'initiator') {
            setQrPayload(detail.qr_payload);
            setQrVisualExpiresAtUtc(detail.qr_visual_expires_at_utc);
            lastAnnouncedQrRef.current = detail.qr_payload;
          }
        } catch {
          // O polling abaixo assume e tenta ressincronizar.
        }
      } else {
        resetToIdle();
      }

      setLoadState('ready');
    } catch (error) {
      if (!mountedRef.current) return;
      setPageError(getApiErrorMessage(error));
      setLoadState('error');
    }
  }, [navigate, resetToIdle, syncServerTime]);

  useEffect(() => {
    void loadInitialState();
    // Carrega apenas na montagem inicial da rota.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* Polling da sessão aberta (pausa em aba oculta e faz backoff em erro) */
  useEffect(() => {
    if (!sessionId || !isOnline) return;
    const interval = getReunionPollInterval({
      status,
      isDocumentHidden,
      consecutiveErrors: consecutivePollErrors,
    });
    if (interval === false) return;

    let cancelled = false;
    const timerId = window.setTimeout(() => {
      const poll = async () => {
        try {
          const detail = await getReunionSessionStatus(sessionId);
          if (cancelled || !mountedRef.current) return;

          setConsecutivePollErrors(0);
          syncServerTime(detail.server_now_utc);
          setRole(detail.role);
          setStatus(detail.status);
          setCloseReason(detail.close_reason);
          setExpiresAtUtc(detail.expires_at_utc);
          setAttemptsRemaining(detail.attempts_remaining);

          if (detail.role === 'initiator' && detail.status === 'CHALLENGE_OPEN') {
            if (
              detail.qr_payload &&
              lastAnnouncedQrRef.current &&
              detail.qr_payload !== lastAnnouncedQrRef.current
            ) {
              announcePolite('QR atualizado.');
            }
            if (detail.qr_payload) {
              lastAnnouncedQrRef.current = detail.qr_payload;
              setQrPayload(detail.qr_payload);
            }
            if (detail.qr_visual_expires_at_utc) {
              setQrVisualExpiresAtUtc(detail.qr_visual_expires_at_utc);
            }
          }

          if (detail.status === 'BOTH_CONFIRMED') {
            clearVolatileSecrets();
            invalidatePairCaches();
            let preservedDate: string | null = null;
            try {
              const updatedHome = await getActiveHomeForReunion();
              if (mountedRef.current) {
                syncServerTime(updatedHome.server_now_utc);
                preservedDate =
                  updatedHome.planned_meeting?.scheduled_for_utc ?? null;
              }
            } catch {
              preservedDate = null;
            }
            if (cancelled || !mountedRef.current) return;
            setCelebration({
              session_id: detail.session_id,
              status: detail.status,
              reunion_id: detail.session_id,
              confirmed_at_utc: detail.closed_at_utc ?? detail.server_now_utc,
              origin_type: preservedDate !== null ? 'SURPRISE' : 'PLANNED',
              next_meeting_cleared: preservedDate === null,
              preserved_next_meeting_at_utc: preservedDate,
              server_now_utc: detail.server_now_utc,
            });
            announceAssertive('Reencontro confirmado pelos dois!');
          } else if (
            detail.status === 'CANCELLED' ||
            detail.status === 'EXPIRED'
          ) {
            clearVolatileSecrets();
            invalidatePairCaches();
            if (detail.close_reason === 'MAX_ATTEMPTS') {
              announceAssertive(
                'Muitas tentativas seguidas. Por segurança, esta confirmação foi encerrada.',
              );
            } else if (detail.status === 'EXPIRED') {
              announceAssertive(
                'O tempo acabou por segurança. Nenhum reencontro foi registrado.',
              );
            } else {
              announceAssertive('A solicitação de reencontro foi cancelada.');
            }
          } else if (detail.status === 'CHALLENGE_OPEN') {
            setPollTick((prev) => prev + 1);
          }
        } catch (error) {
          if (cancelled || !mountedRef.current) return;
          if (isApiError(error) && error.code === 'SESSION_EXPIRED') {
            setStatus('EXPIRED');
            clearVolatileSecrets();
            invalidatePairCaches();
            return;
          }
          setConsecutivePollErrors((prev) => prev + 1);
        }
      };

      void poll();
    }, interval);

    return () => {
      cancelled = true;
      window.clearTimeout(timerId);
    };
  }, [
    announceAssertive,
    announcePolite,
    clearVolatileSecrets,
    consecutivePollErrors,
    invalidatePairCaches,
    isDocumentHidden,
    isOnline,
    pollTick,
    sessionId,
    status,
    syncServerTime,
  ]);

  const handleStartSession = async () => {
    if (!isOnline || starting) return;
    setStarting(true);
    setActionError(null);

    if (!startIdempotencyKeyRef.current) {
      startIdempotencyKeyRef.current = createIdempotencyKey();
    }

    try {
      const response = await startReunionSession(startIdempotencyKeyRef.current);
      if (!mountedRef.current) return;
      startIdempotencyKeyRef.current = null;
      syncServerTime(response.server_now_utc);
      setSessionId(response.session_id);
      setRole(response.role);
      setStatus(response.status);
      setCloseReason(null);
      setExpiresAtUtc(response.expires_at_utc);
      setQrPayload(response.qr_payload);
      setQrVisualExpiresAtUtc(response.qr_visual_expires_at_utc);
      setShortCode(response.short_code);
      setAttemptsRemaining(response.attempts_remaining);
      setCelebration(null);
      setConsecutivePollErrors(0);
      setPollTick(0);
      lastAnnouncedQrRef.current = response.qr_payload;
      invalidatePairCaches();
      announcePolite('Solicitação de reencontro aberta.');
    } catch (error) {
      if (!mountedRef.current) return;
      if (isApiError(error) && error.code === 'SESSION_ALREADY_OPEN') {
        startIdempotencyKeyRef.current = null;
        await loadInitialState();
        return;
      }
      if (!isApiError(error) || !error.isNetworkError) {
        startIdempotencyKeyRef.current = null;
      }
      const message = getApiErrorMessage(error);
      setActionError(message);
      announceAssertive(message);
    } finally {
      if (mountedRef.current) {
        setStarting(false);
      }
    }
  };

  const handleCancelSession = async () => {
    if (!sessionId || !isOnline || cancelling) return;
    setCancelling(true);
    setActionError(null);

    try {
      const response = await cancelReunionSession(sessionId);
      if (!mountedRef.current) return;
      syncServerTime(response.server_now_utc);
      setStatus(response.status);
      setCloseReason(response.close_reason);
      clearVolatileSecrets();
      invalidatePairCaches();
      announceAssertive('A solicitação de reencontro foi cancelada.');
    } catch (error) {
      if (!mountedRef.current) return;
      const message = getApiErrorMessage(error);
      setActionError(message);
      announceAssertive(message);
    } finally {
      if (mountedRef.current) {
        setCancelling(false);
      }
    }
  };

  const submitEvidence = async (
    evidenceType: ReunionEvidenceType,
    rawPayload: string,
  ) => {
    if (!sessionId || !isOnline || confirming) return;

    const payload =
      evidenceType === 'short_code'
        ? stripShortCode(rawPayload)
        : rawPayload.trim();

    if (evidenceType === 'short_code' && payload.length !== 8) {
      setActionError('Informe os 8 caracteres do código curto.');
      return;
    }
    if (!payload) {
      setActionError('Leia o QR Code ou digite o código curto.');
      return;
    }

    const signature = `${evidenceType}:${payload}`;
    let idempotencyKey = confirmIdempotencyRef.current?.key ?? null;
    if (!idempotencyKey || confirmIdempotencyRef.current?.signature !== signature) {
      idempotencyKey = createIdempotencyKey();
      confirmIdempotencyRef.current = { signature, key: idempotencyKey };
    }

    setConfirming(true);
    setActionError(null);
    setQrRotatedNotice(false);

    try {
      const response = await confirmReunionSession(
        sessionId,
        { evidence_type: evidenceType, payload },
        idempotencyKey,
      );
      if (!mountedRef.current) return;

      syncServerTime(response.server_now_utc);
      clearVolatileSecrets();
      setStatus(response.status);
      setCelebration(response);
      invalidatePairCaches();
      announceAssertive('Reencontro confirmado pelos dois!');
    } catch (error) {
      if (!mountedRef.current) return;

      if (isApiError(error)) {
        if (!error.isNetworkError) {
          confirmIdempotencyRef.current = null;
        }

        if (error.code === 'INVALID_EVIDENCE') {
          if (evidenceType === 'qr_token') {
            setPendingQrPayload(null);
            setQrRotatedNotice(true);
            setScannerOpen(true);
            const msg =
              'O QR acabou de atualizar. Escaneie novamente ou use o código curto.';
            setActionError(msg);
            announceAssertive(msg);
          } else {
            // Sincroniza attempts_remaining autoritativo do PostgreSQL
            try {
              const latest = await getReunionSessionStatus(sessionId);
              if (mountedRef.current) {
                syncServerTime(latest.server_now_utc);
                setAttemptsRemaining(latest.attempts_remaining);
                setStatus(latest.status);
                setCloseReason(latest.close_reason);
                if (latest.status !== 'CHALLENGE_OPEN') {
                  clearVolatileSecrets();
                  invalidatePairCaches();
                }
              }
            } catch {
              // Mantém feedback de erro abaixo
            }
            const msg = getApiErrorMessage(error);
            setActionError(msg);
            announceAssertive(msg);
          }
          return;
        }

        if (error.code === 'SESSION_LOCKED_MAX_ATTEMPTS') {
          setAttemptsRemaining(0);
          setStatus('CANCELLED');
          setCloseReason('MAX_ATTEMPTS');
          clearVolatileSecrets();
          invalidatePairCaches();
          announceAssertive(
            'Muitas tentativas seguidas. Por segurança, esta confirmação foi encerrada.',
          );
          return;
        }

        if (error.code === 'SESSION_EXPIRED') {
          setStatus('EXPIRED');
          setCloseReason('EXPIRED');
          clearVolatileSecrets();
          invalidatePairCaches();
          announceAssertive(
            'O tempo acabou por segurança. Nenhum reencontro foi registrado.',
          );
          return;
        }

        if (error.code === 'SESSION_NOT_OPEN') {
          setStatus('CANCELLED');
          clearVolatileSecrets();
          invalidatePairCaches();
          announceAssertive(getApiErrorMessage(error));
          return;
        }

        if (error.code === 'RATE_LIMITED') {
          const hint = extractRetryHint(error.retryAfterSeconds);
          const msg = hint
            ? `${getApiErrorMessage(error)} ${hint}`
            : getApiErrorMessage(error);
          setActionError(msg);
          announceAssertive(msg);
          return;
        }
      }

      const fallbackMessage = getApiErrorMessage(error);
      setActionError(fallbackMessage);
      announceAssertive(fallbackMessage);
    } finally {
      if (mountedRef.current) {
        setConfirming(false);
      }
    }
  };

  const handleQrDecoded = useCallback((decodedPayload: string) => {
    setScannerOpen(false);
    setQrRotatedNotice(false);
    setActionError(null);
    setPendingQrPayload(decodedPayload);
    announcePolite('QR Code lido. Confirme que vocês estão juntos.');
  }, [announcePolite]);

  const handleSwitchToShortCode = useCallback(() => {
    setScannerOpen(false);
    setPendingQrPayload(null);
    setActionError(null);
    window.setTimeout(() => {
      shortCodeInputRef.current?.focus();
    }, 0);
  }, []);

  const serverNowMs = getServerNowMs();
  const sessionCountdown = formatSessionCountdown(expiresAtUtc, serverNowMs);
  const qrRemainingSeconds = computeQrRemainingSeconds(
    qrVisualExpiresAtUtc,
    serverNowMs,
  );

  const isOpen = status === 'CHALLENGE_OPEN' && Boolean(sessionId);
  const isLocked = status === 'CANCELLED' && closeReason === 'MAX_ATTEMPTS';
  const isExpired = status === 'EXPIRED' || closeReason === 'EXPIRED';
  const isCancelled = status === 'CANCELLED' && !isLocked && !isExpired;

  const statusBanner = (() => {
    if (!isOnline) {
      return (
        <StatusBanner
          variant="offline"
          message="Sem conexão · Esta ação precisa de internet para continuar."
        />
      );
    }
    if (loadState === 'loading') {
      return <StatusBanner variant="syncing" message="Atualizando informações…" />;
    }
    if (celebration) {
      return (
        <StatusBanner
          variant="success"
          message="Reencontro confirmado pelos dois!"
        />
      );
    }
    if (isOpen && role === 'initiator') {
      return (
        <StatusBanner
          variant="info"
          politeness="off"
          className="tabular-nums"
          message={`Aguardando · ${sessionCountdown}`}
        />
      );
    }
    if (isOpen && role === 'responder') {
      return (
        <StatusBanner
          variant="info"
          politeness="off"
          className="tabular-nums"
          message={`Sessão aberta · ${sessionCountdown}`}
        />
      );
    }
    if (isLocked) {
      return (
        <StatusBanner
          variant="danger"
          message="Confirmação encerrada por segurança"
        />
      );
    }
    if (isExpired) {
      return (
        <StatusBanner
          variant="warning"
          message="O tempo acabou por segurança"
        />
      );
    }
    return <StatusBanner variant="online" message="Sincronizado agora" />;
  })();

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {statusBanner}
          <ColdStartNotice />
        </div>
      }
      header={
        <div className="flex items-center justify-between gap-2">
          <Link
            to="/"
            className="min-h-11 min-w-11 inline-flex items-center gap-1.5 rounded-xl px-2 text-sm font-medium text-secondary hover:text-primary"
          >
            <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Voltar</span>
          </Link>
          <span className="text-sm font-semibold text-primary">Reencontro</span>
          <div className="w-11" aria-hidden="true" />
        </div>
      }
    >
      <div className="flex flex-1 flex-col gap-4">
        <h1
          ref={headingRef}
          className="text-[22px] font-semibold leading-tight text-primary text-center"
        >
          {celebration
            ? 'Momento registrado'
            : isOpen && role === 'responder'
              ? 'Confirmar que estão juntos'
              : isOpen && role === 'initiator'
                ? 'Confirmação em andamento'
                : 'Confirmar reencontro'}
        </h1>

        {loadState === 'loading' ? (
          <Card className="py-8 text-center space-y-2">
            <p className="text-sm text-secondary">
              Verificando se há uma confirmação aberta…
            </p>
          </Card>
        ) : null}

        {loadState === 'error' ? (
          <Card variant="danger" className="space-y-4">
            <p className="text-sm font-medium leading-relaxed">
              {pageError ?? 'Não foi possível carregar o estado do reencontro.'}
            </p>
            <PrimaryButton
              onClick={() => void loadInitialState()}
              offline={!isOnline}
            >
              Tentar novamente
            </PrimaryButton>
          </Card>
        ) : null}

        {loadState === 'ready' && celebration ? (
          <ReunionCelebrationCard
            confirmedAtUtc={celebration.confirmed_at_utc}
            originType={celebration.origin_type}
            nextMeetingCleared={celebration.next_meeting_cleared}
            preservedNextMeetingAtUtc={celebration.preserved_next_meeting_at_utc}
            onGoHistory={() => navigate('/historico')}
            onGoHome={() => navigate('/')}
          />
        ) : null}

        {/* Estado terminal: bloqueado por 5 erros */}
        {loadState === 'ready' && !celebration && isLocked ? (
          <Card variant="danger" className="space-y-4 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface text-danger-text">
              <ShieldAlert className="h-6 w-6" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-lg font-semibold">
                Muitas tentativas seguidas
              </h2>
              <p className="text-sm leading-relaxed">
                Por segurança, esta confirmação foi encerrada. Nenhum reencontro
                foi registrado.
              </p>
            </div>
            <PrimaryButton
              onClick={() => {
                resetToIdle();
                void handleStartSession();
              }}
              loading={starting}
              offline={!isOnline}
            >
              Iniciar nova confirmação
            </PrimaryButton>
          </Card>
        ) : null}

        {/* Estado terminal: sessão expirada (3 min) */}
        {loadState === 'ready' && !celebration && isExpired ? (
          <Card variant="warning" className="space-y-4 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface text-warning-text">
              <Clock className="h-6 w-6" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-lg font-semibold">
                O tempo acabou por segurança
              </h2>
              <p className="text-sm leading-relaxed">
                Nenhum reencontro foi registrado. Quando estiverem juntos,
                iniciem uma nova confirmação.
              </p>
            </div>
            <PrimaryButton
              onClick={() => {
                resetToIdle();
                void handleStartSession();
              }}
              loading={starting}
              offline={!isOnline}
            >
              Iniciar nova confirmação
            </PrimaryButton>
          </Card>
        ) : null}

        {/* Estado terminal: cancelado em 1 toque */}
        {loadState === 'ready' && !celebration && isCancelled ? (
          <Card className="space-y-4 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-app text-secondary">
              <XCircle className="h-6 w-6" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <h2 className="text-lg font-semibold text-primary">
                A solicitação de reencontro foi cancelada
              </h2>
              <p className="text-sm leading-relaxed text-secondary">
                Nenhum reencontro foi registrado.
              </p>
            </div>
            <div className="flex flex-col gap-2">
              <PrimaryButton
                onClick={() => {
                  resetToIdle();
                  void handleStartSession();
                }}
                loading={starting}
                offline={!isOnline}
              >
                Iniciar nova confirmação
              </PrimaryButton>
              <SecondaryButton onClick={() => navigate('/')}>
                Voltar ao início
              </SecondaryButton>
            </div>
          </Card>
        ) : null}

        {/* Pessoa A (Iniciou) */}
        {loadState === 'ready' && !celebration && isOpen && role === 'initiator' ? (
          <>
            <QrPresenterCard
              partnerDisplayName={partnerDisplayName}
              qrPayload={qrPayload}
              remainingSeconds={qrRemainingSeconds}
              shortCode={shortCode}
              cancelling={cancelling}
              offline={!isOnline}
              onCancel={handleCancelSession}
            />
            {actionError ? (
              <div
                role="alert"
                className="rounded-xl bg-danger-bg px-3 py-2 text-sm font-medium text-danger-text"
              >
                {actionError}
              </div>
            ) : null}
          </>
        ) : null}

        {/* Pessoa B (Valida) */}
        {loadState === 'ready' && !celebration && isOpen && role === 'responder' ? (
          <div className="space-y-4">
            {pendingQrPayload ? (
              <Card variant="success" className="space-y-4 text-center">
                <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-surface text-success-text">
                  <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
                </div>
                <div className="space-y-1">
                  <h2 className="text-base font-semibold">QR Code lido!</h2>
                  <p className="text-sm leading-relaxed">
                    Toque abaixo para confirmar o reencontro com{' '}
                    {partnerDisplayName ?? 'seu par'}.
                  </p>
                </div>
                {actionError ? (
                  <p
                    role="alert"
                    className="rounded-xl bg-danger-bg px-3 py-2 text-sm font-medium text-danger-text"
                  >
                    {actionError}
                  </p>
                ) : null}
                <div className="flex flex-col gap-2">
                  <PrimaryButton
                    onClick={() => void submitEvidence('qr_token', pendingQrPayload)}
                    loading={confirming}
                    loadingLabel="Confirmando…"
                    offline={!isOnline}
                  >
                    Confirmar que estamos juntos
                  </PrimaryButton>
                  <SecondaryButton
                    onClick={() => {
                      setPendingQrPayload(null);
                      setActionError(null);
                      setScannerOpen(true);
                    }}
                    disabled={confirming}
                  >
                    Escanear outro QR
                  </SecondaryButton>
                </div>
              </Card>
            ) : (
              <>
                <Card variant="info" className="space-y-3">
                  <div className="flex items-start gap-3">
                    <Camera className="h-5 w-5 shrink-0 mt-0.5" aria-hidden="true" />
                    <p className="text-sm font-medium leading-relaxed">
                      Usamos a câmera só agora para ler o QR. Nada é salvo ou
                      enviado.
                    </p>
                  </div>
                  <PrimaryButton
                    onClick={() => {
                      setActionError(null);
                      setQrRotatedNotice(false);
                      setScannerOpen(true);
                    }}
                    disabled={confirming || attemptsRemaining === 0}
                    offline={!isOnline}
                  >
                    Ler QR com a câmera
                  </PrimaryButton>
                </Card>

                <Card className="space-y-4">
                  <ShortCodeInput
                    inputRef={shortCodeInputRef}
                    value={shortCodeInput}
                    onChange={(nextValue) => {
                      setShortCodeInput(nextValue);
                      if (actionError) setActionError(null);
                    }}
                    attemptsRemaining={attemptsRemaining}
                    maxAttempts={MAX_ATTEMPTS}
                    error={actionError}
                    disabled={confirming || !isOnline}
                    locked={isLocked}
                  />

                  <PrimaryButton
                    onClick={() => void submitEvidence('short_code', shortCodeInput)}
                    loading={confirming}
                    loadingLabel="Confirmando…"
                    offline={!isOnline}
                    disabled={
                      shortCodeInput.length !== 8 || attemptsRemaining === 0
                    }
                  >
                    Confirmar que estamos juntos
                  </PrimaryButton>
                </Card>
              </>
            )}

            <SecondaryButton
              onClick={() => void handleCancelSession()}
              loading={cancelling}
              loadingLabel="Cancelando…"
              disabled={confirming || !isOnline}
            >
              {isOnline ? 'Cancelar solicitação' : 'Requer internet para cancelar'}
            </SecondaryButton>
          </div>
        ) : null}

        {/* Estado inicial sem sessão aberta */}
        {loadState === 'ready' && !celebration && !isOpen && !isLocked && !isExpired && !isCancelled ? (
          <Card className="space-y-4 text-center">
            <div
              className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-info-bg text-info-text"
              aria-hidden="true"
            >
              <QrCode className="h-7 w-7" />
            </div>

            <div className="space-y-2">
              <h2 className="text-lg font-semibold text-primary">
                Vocês estão juntos agora?
              </h2>
              <p className="text-sm leading-relaxed text-secondary">
                Um de vocês inicia e mostra o QR Code dinâmico (ou código curto
                de 8 caracteres). O outro confirma na hora — sem GPS e sem
                rastreamento.
              </p>
              <p className="text-xs leading-relaxed text-secondary flex items-center justify-center gap-1.5">
                <Users className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>A solicitação vale por 3 minutos e pode ser cancelada em 1 toque.</span>
              </p>
            </div>

            {actionError ? (
              <div
                role="alert"
                className="rounded-xl bg-danger-bg px-3 py-2 text-sm font-medium text-danger-text"
              >
                {actionError}
              </div>
            ) : null}

            <PrimaryButton
              onClick={() => void handleStartSession()}
              loading={starting}
              loadingLabel="Iniciando…"
              offline={!isOnline}
            >
              Iniciar confirmação (mostrar QR)
            </PrimaryButton>
          </Card>
        ) : null}
      </div>

      <QrScannerSheet
        open={scannerOpen && isOpen && role === 'responder'}
        onClose={() => setScannerOpen(false)}
        onSwitchToShortCode={handleSwitchToShortCode}
        onDecoded={handleQrDecoded}
        disabled={!isOnline}
        busy={confirming}
        rotatedNotice={qrRotatedNotice}
        onClearRotatedNotice={() => {
          setQrRotatedNotice(false);
          setActionError(null);
        }}
      />
    </AppShell>
  );
}
