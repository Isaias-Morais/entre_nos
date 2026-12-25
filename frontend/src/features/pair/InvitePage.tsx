import { useEffect, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router';
import { AlertTriangle, CheckCircle2, HeartHandshake } from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import {
  createIdempotencyKey,
  getApiErrorMessage,
  isApiError,
  useAuthSession,
  type InvitePreviewResponse,
} from '@/shared/api';
import { useServerClock } from '@/shared/clock';
import { isInAppBrowser, useOnlineStatus } from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  InAppBrowserNotice,
  PrimaryButton,
  SecondaryButton,
  StatusBanner,
} from '@/shared/ui';
import { acceptInvite, previewInvite } from './api';

interface InviteLocationState {
  inviteToken?: string;
}

const GENERIC_INVITE_ERROR =
  'Este link não é válido ou já expirou. Peça um novo ao seu par.';

interface ExtractedInvite {
  token: string | null;
  originalUrl: string | undefined;
}

function readInitialInvite(state: InviteLocationState | null): ExtractedInvite {
  if (typeof window !== 'undefined') {
    const rawHash = window.location.hash;
    if (rawHash && rawHash.length > 1) {
      const token = rawHash.slice(1).trim();
      const originalUrl =
        token.length > 0
          ? `${window.location.origin}/convite#${token}`
          : undefined;
      return { token: token.length > 0 ? token : null, originalUrl };
    }
  }

  const stateToken =
    typeof state?.inviteToken === 'string' && state.inviteToken.trim().length > 0
      ? state.inviteToken.trim()
      : null;
  const fallbackUrl =
    stateToken && typeof window !== 'undefined'
      ? `${window.location.origin}/convite#${stateToken}`
      : undefined;
  return { token: stateToken, originalUrl: fallbackUrl };
}

type PreviewState =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'valid'; data: InvitePreviewResponse }
  | { kind: 'self_invite' }
  | { kind: 'already_paired' }
  | { kind: 'invalid'; message: string };

export function InvitePage() {
  const navigate = useNavigate();
  const location = useLocation();
  const isOnline = useOnlineStatus();
  const { status } = useAuthSession();
  const { announce } = useLiveAnnouncer();

  useDocumentTitle('Conectar — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('invite');

  const { syncServerTime, formatDateTime } = useServerClock();
  const inAppDetected = isInAppBrowser();

  const [extracted] = useState<ExtractedInvite>(() =>
    readInitialInvite((location.state as InviteLocationState | null) ?? null),
  );
  const [inviteToken, setInviteToken] = useState<string | null>(
    extracted.token,
  );
  const [previewState, setPreviewState] = useState<PreviewState>({
    kind: 'idle',
  });
  const [accepting, setAccepting] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const acceptKeyRef = useRef<string | null>(null);

  /* Limpa imediatamente o fragmento #<token> da barra de endereço e do histórico. */
  useEffect(() => {
    if (typeof window !== 'undefined' && window.location.hash) {
      window.history.replaceState(null, '', '/convite');
    }
  }, []);

  /* Busca prévia mínima do convite assim que usuário estiver autenticado. */
  useEffect(() => {
    if (status !== 'authenticated') return;
    if (!inviteToken) {
      setPreviewState({ kind: 'invalid', message: GENERIC_INVITE_ERROR });
      return;
    }

    let cancelled = false;
    setPreviewState({ kind: 'loading' });
    setActionError(null);

    previewInvite(inviteToken)
      .then((data) => {
        if (cancelled) return;
        syncServerTime(data.server_now_utc);
        setPreviewState({ kind: 'valid', data });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (isApiError(error)) {
          if (error.code === 'SELF_INVITE_NOT_ALLOWED') {
            setPreviewState({ kind: 'self_invite' });
            return;
          }
          if (error.code === 'ALREADY_PAIRED') {
            setPreviewState({ kind: 'already_paired' });
            return;
          }
          if (
            error.code === 'INVITE_INVALID_OR_EXPIRED' ||
            error.status === 404 ||
            error.status === 400
          ) {
            setPreviewState({ kind: 'invalid', message: GENERIC_INVITE_ERROR });
            return;
          }
          setPreviewState({
            kind: 'invalid',
            message: getApiErrorMessage(error),
          });
          return;
        }
        setPreviewState({ kind: 'invalid', message: GENERIC_INVITE_ERROR });
      });

    return () => {
      cancelled = true;
    };
  }, [status, inviteToken, syncServerTime]);

  const handleAccept = async () => {
    if (!inviteToken || accepting || !isOnline) return;
    setActionError(null);
    if (!acceptKeyRef.current) {
      acceptKeyRef.current = createIdempotencyKey();
    }

    setAccepting(true);
    try {
      await acceptInvite(
        { token: inviteToken, consent_accepted: true },
        acceptKeyRef.current,
      );
      acceptKeyRef.current = null;
      setInviteToken(null);
      announce('Vínculo confirmado com sucesso.', 'polite');
      navigate('/', { replace: true });
    } catch (error) {
      if (isApiError(error)) {
        if (error.code === 'SELF_INVITE_NOT_ALLOWED') {
          setPreviewState({ kind: 'self_invite' });
          return;
        }
        if (error.code === 'ALREADY_PAIRED') {
          setPreviewState({ kind: 'already_paired' });
          return;
        }
        if (
          error.code === 'INVITE_INVALID_OR_EXPIRED' ||
          error.status === 404
        ) {
          setPreviewState({ kind: 'invalid', message: GENERIC_INVITE_ERROR });
          return;
        }
        if (!error.isNetworkError) {
          acceptKeyRef.current = null;
        }
      }
      const message = getApiErrorMessage(error);
      setActionError(message);
      announce(message, 'assertive');
    } finally {
      setAccepting(false);
    }
  };

  const handleDecline = () => {
    setInviteToken(null);
    acceptKeyRef.current = null;
    navigate('/conectar', { replace: true });
  };

  /* Redireciona deslogado fora de in-app browser levando o token só em memória (state). */
  if (status === 'unauthenticated' && inviteToken && !inAppDetected) {
    return (
      <Navigate to="/entrar" replace state={{ inviteToken }} />
    );
  }

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · Conecte-se à internet para validar o convite."
            />
          ) : null}
          <ColdStartNotice />
        </div>
      }
    >
      <div className="flex flex-1 flex-col gap-4 py-4">
        {extracted.originalUrl ? (
          <InAppBrowserNotice copyUrl={extracted.originalUrl} />
        ) : (
          <InAppBrowserNotice />
        )}

        {status === 'loading' ? (
          <Card className="text-center py-8">
            <h1 ref={headingRef} className="text-lg font-semibold text-primary">
              Verificando sessão…
            </h1>
            <p className="mt-1 text-sm text-secondary">
              Só um instante enquanto preparamos seu convite.
            </p>
          </Card>
        ) : status === 'unauthenticated' ? (
          inviteToken ? (
            <Card className="space-y-4 text-center">
              <div
                className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-info-bg text-info-text"
                aria-hidden="true"
              >
                <HeartHandshake className="h-7 w-7" />
              </div>
              <div className="space-y-1.5">
                <h1
                  ref={headingRef}
                  className="text-xl font-semibold text-primary"
                >
                  Você recebeu um convite
                </h1>
                <p className="text-sm leading-relaxed text-secondary">
                  Recomendamos abrir este link no Safari ou Chrome. Se preferir
                  continuar aqui, entre ou crie sua conta para ver os detalhes.
                </p>
              </div>
              <div className="space-y-2">
                <PrimaryButton
                  onClick={() =>
                    navigate('/entrar', { state: { inviteToken } })
                  }
                >
                  Entrar para ver o convite
                </PrimaryButton>
                <SecondaryButton
                  onClick={() =>
                    navigate('/cadastro', { state: { inviteToken } })
                  }
                >
                  Criar conta
                </SecondaryButton>
              </div>
            </Card>
          ) : (
            <Card variant="warning" className="space-y-4 text-center">
              <AlertTriangle className="mx-auto h-8 w-8" aria-hidden="true" />
              <div className="space-y-1">
                <h1 ref={headingRef} className="text-lg font-semibold">
                  Convite indisponível
                </h1>
                <p className="text-sm leading-relaxed">
                  {GENERIC_INVITE_ERROR}
                </p>
              </div>
              <Link
                to="/entrar"
                className="min-h-11 w-full inline-flex items-center justify-center rounded-xl border border-input bg-surface px-4 py-2.5 text-sm font-semibold text-primary hover:bg-app"
              >
                Voltar ao início
              </Link>
            </Card>
          )
        ) : previewState.kind === 'loading' || previewState.kind === 'idle' ? (
          <Card className="text-center py-8">
            <h1 ref={headingRef} className="text-lg font-semibold text-primary">
              Validando convite…
            </h1>
            <p className="mt-1 text-sm text-secondary">
              Conferindo a validade com o servidor.
            </p>
          </Card>
        ) : previewState.kind === 'valid' ? (
          <Card className="space-y-4">
            <div className="text-center space-y-2">
              <div
                className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-info-bg text-info-text"
                aria-hidden="true"
              >
                <HeartHandshake className="h-7 w-7" />
              </div>
              <h1
                ref={headingRef}
                className="text-xl font-semibold text-primary break-words"
              >
                Convite de {previewState.data.inviter_display_name}
              </h1>
              <p className="text-sm text-secondary">
                Válido até{' '}
                <span className="tabular-nums">
                  {formatDateTime(previewState.data.expires_at_utc)}
                </span>
              </p>
            </div>

            <div className="rounded-xl bg-app p-4 space-y-2">
              <p className="text-sm font-semibold text-primary">
                Ao aceitar, vocês compartilharão:
              </p>
              <ul className="space-y-1.5 text-sm text-secondary list-disc pl-5">
                {previewState.data.shares.length > 0 ? (
                  previewState.data.shares.map((item) => (
                    <li key={item}>{item}</li>
                  ))
                ) : (
                  <>
                    <li>Próxima data e contadores</li>
                    <li>Confirmação mútua de reencontro</li>
                    <li>Histórico de encontros juntos</li>
                  </>
                )}
              </ul>
            </div>

            {actionError ? (
              <div
                role="alert"
                aria-live="assertive"
                className="rounded-xl border border-subtle bg-danger-bg px-3 py-2.5 text-sm font-medium text-danger-text"
              >
                {actionError}
              </div>
            ) : null}

            <div className="space-y-2">
              <PrimaryButton
                onClick={() => void handleAccept()}
                loading={accepting}
                loadingLabel="Confirmando vínculo…"
                offline={!isOnline}
              >
                Aceitar vínculo
              </PrimaryButton>
              <SecondaryButton
                onClick={handleDecline}
                disabled={accepting}
              >
                Recusar
              </SecondaryButton>
            </div>
          </Card>
        ) : previewState.kind === 'self_invite' ? (
          <Card variant="info" className="space-y-4 text-center">
            <h1 ref={headingRef} className="text-lg font-semibold">
              Este convite foi criado por você
            </h1>
            <p className="text-sm leading-relaxed">
              Envie este link para sua pessoa aceitar o vínculo a partir da
              conta dela.
            </p>
            <SecondaryButton
              onClick={() => navigate('/conectar', { replace: true })}
            >
              Voltar para Conectar
            </SecondaryButton>
          </Card>
        ) : previewState.kind === 'already_paired' ? (
          <Card variant="success" className="space-y-4 text-center">
            <CheckCircle2 className="mx-auto h-8 w-8" aria-hidden="true" />
            <div className="space-y-1">
              <h1 ref={headingRef} className="text-lg font-semibold">
                Você já possui um vínculo ativo
              </h1>
              <p className="text-sm leading-relaxed">
                Cada conta pode manter apenas um vínculo ativo por vez.
              </p>
            </div>
            <SecondaryButton onClick={() => navigate('/', { replace: true })}>
              Ir para o início
            </SecondaryButton>
          </Card>
        ) : (
          <Card variant="warning" className="space-y-4 text-center">
            <AlertTriangle className="mx-auto h-8 w-8" aria-hidden="true" />
            <div className="space-y-1">
              <h1 ref={headingRef} className="text-lg font-semibold">
                Não foi possível abrir o convite
              </h1>
              <p className="text-sm leading-relaxed">{previewState.message}</p>
            </div>
            <SecondaryButton
              onClick={() => navigate('/conectar', { replace: true })}
            >
              Voltar para Conectar
            </SecondaryButton>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
