import { useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router';
import { Info } from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import {
  apiClient,
  extractRetryHint,
  getApiErrorMessage,
  isApiError,
  useAuthSession,
  type HomeResponse,
} from '@/shared/api';
import { getLocalTimeZone, isValidTimeZone } from '@/shared/clock';
import { useOnlineStatus } from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  FormField,
  InAppBrowserNotice,
  PrimaryButton,
  StatusBanner,
} from '@/shared/ui';
import {
  loginAccount,
  PRIVACY_POLICY_VERSION,
  registerAccount,
} from './api';

export interface AuthLocationState {
  inviteToken?: string;
}

export interface AuthPageProps {
  mode: 'login' | 'register';
}

const MIN_NAME_LENGTH = 2;
const MAX_NAME_LENGTH = 30;
const MIN_PASSWORD_LENGTH = 10;
const MAX_PASSWORD_LENGTH = 128;

export function AuthPage({ mode }: AuthPageProps) {
  const isRegister = mode === 'register';
  const navigate = useNavigate();
  const location = useLocation();
  const isOnline = useOnlineStatus();
  const { setAuthenticatedSession } = useAuthSession();
  const { announce } = useLiveAnnouncer();

  useDocumentTitle('Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>(mode);

  const locationState = (location.state as AuthLocationState | null) ?? null;
  const inviteToken =
    typeof locationState?.inviteToken === 'string' &&
    locationState.inviteToken.trim().length > 0
      ? locationState.inviteToken
      : null;

  const [displayName, setDisplayName] = useState('');
  const [timezoneIana, setTimezoneIana] = useState(() => getLocalTimeZone());
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [acceptedPolicies, setAcceptedPolicies] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [retryHint, setRetryHint] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{
    displayName?: string;
    timezoneIana?: string;
    email?: string;
    password?: string;
    policies?: string;
  }>({});

  const preservedInviteState = inviteToken ? { inviteToken } : undefined;
  const inviteCopyUrl =
    inviteToken && typeof window !== 'undefined'
      ? `${window.location.origin}/convite#${inviteToken}`
      : undefined;

  const validateFields = (): boolean => {
    const nextErrors: typeof fieldErrors = {};
    const trimmedEmail = email.trim();

    if (!trimmedEmail || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(trimmedEmail)) {
      nextErrors.email = 'Informe um e-mail válido.';
    }

    if (isRegister) {
      const trimmedName = displayName.trim();
      if (
        trimmedName.length < MIN_NAME_LENGTH ||
        trimmedName.length > MAX_NAME_LENGTH
      ) {
        nextErrors.displayName = `Use entre ${MIN_NAME_LENGTH} e ${MAX_NAME_LENGTH} caracteres.`;
      }

      const trimmedTz = timezoneIana.trim();
      if (trimmedTz.length > 0 && !isValidTimeZone(trimmedTz)) {
        nextErrors.timezoneIana =
          'Fuso horário não reconhecido. Ex.: America/Sao_Paulo.';
      }

      if (password.length < MIN_PASSWORD_LENGTH) {
        nextErrors.password = `A senha deve ter ao menos ${MIN_PASSWORD_LENGTH} caracteres.`;
      } else if (password.length > MAX_PASSWORD_LENGTH) {
        nextErrors.password = `A senha pode ter no máximo ${MAX_PASSWORD_LENGTH} caracteres.`;
      }

      if (!acceptedPolicies) {
        nextErrors.policies =
          'Marque a caixa para concordar com os Termos e o Aviso de Privacidade.';
      }
    } else if (password.length === 0) {
      nextErrors.password = 'Informe sua senha.';
    }

    setFieldErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting || !isOnline) return;

    setFormError(null);
    setRetryHint(null);

    if (!validateFields()) {
      announce('Confira os campos destacados antes de continuar.', 'assertive');
      return;
    }

    setSubmitting(true);
    try {
      if (isRegister) {
        const trimmedTz = timezoneIana.trim();
        const session = await registerAccount({
          email: email.trim(),
          password,
          display_name: displayName.trim(),
          timezone_iana: trimmedTz.length > 0 ? trimmedTz : null,
          accept_terms: acceptedPolicies,
          accept_privacy: acceptedPolicies,
          privacy_policy_version: PRIVACY_POLICY_VERSION,
        });
        setAuthenticatedSession(session);
        announce('Conta criada com sucesso.', 'polite');

        if (inviteToken) {
          navigate('/convite', { replace: true, state: { inviteToken } });
        } else {
          navigate('/conectar', { replace: true });
        }
        return;
      }

      const session = await loginAccount({
        email: email.trim(),
        password,
      });
      setAuthenticatedSession(session);
      announce('Acesso confirmado.', 'polite');

      if (inviteToken) {
        navigate('/convite', { replace: true, state: { inviteToken } });
        return;
      }

      try {
        const home = await apiClient.get<HomeResponse>('/api/v1/home');
        navigate(home.state === 'unpaired' ? '/conectar' : '/', {
          replace: true,
        });
      } catch {
        navigate('/', { replace: true });
      }
    } catch (error) {
      const message = getApiErrorMessage(error);
      const hint = isApiError(error)
        ? extractRetryHint(error.retryAfterSeconds)
        : null;
      setFormError(message);
      setRetryHint(hint);
      announce(message, 'assertive');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · Entre quando a internet voltar."
            />
          ) : null}
          <ColdStartNotice />
        </div>
      }
    >
      <div className="flex flex-col gap-5 py-2">
        <div className="text-center space-y-1">
          <h1
            ref={headingRef}
            className="text-2xl font-semibold tracking-tight text-primary"
          >
            Entre Nós
          </h1>
          <p className="text-sm text-secondary">
            Um espaço só de vocês dois.
          </p>
        </div>

        {inviteToken ? (
          <div className="space-y-3">
            <InAppBrowserNotice copyUrl={inviteCopyUrl} />
            <Card variant="info" role="status">
              <div className="flex items-start gap-2">
                <Info className="h-5 w-5 shrink-0 mt-0.5" aria-hidden="true" />
                <p className="text-sm leading-snug">
                  {isRegister
                    ? 'Crie sua conta para visualizar e responder ao convite recebido.'
                    : 'Entre na sua conta para visualizar e responder ao convite recebido.'}
                </p>
              </div>
            </Card>
          </div>
        ) : null}

        <Card>
          <nav
            aria-label="Alternar entre entrar e criar conta"
            className="grid grid-cols-2 gap-2 rounded-xl bg-app p-1"
          >
            <Link
              to="/entrar"
              state={preservedInviteState}
              aria-current={!isRegister ? 'page' : undefined}
              onClick={() => {
                setFormError(null);
                setRetryHint(null);
                setFieldErrors({});
              }}
              className={[
                'min-h-11 inline-flex items-center justify-center rounded-lg px-3 py-2 text-sm font-semibold transition-colors motion-reduce:transition-none',
                !isRegister
                  ? 'bg-surface text-primary shadow-card'
                  : 'text-secondary hover:text-primary',
              ].join(' ')}
            >
              Entrar
            </Link>
            <Link
              to="/cadastro"
              state={preservedInviteState}
              aria-current={isRegister ? 'page' : undefined}
              onClick={() => {
                setFormError(null);
                setRetryHint(null);
                setFieldErrors({});
              }}
              className={[
                'min-h-11 inline-flex items-center justify-center rounded-lg px-3 py-2 text-sm font-semibold transition-colors motion-reduce:transition-none',
                isRegister
                  ? 'bg-surface text-primary shadow-card'
                  : 'text-secondary hover:text-primary',
              ].join(' ')}
            >
              Criar conta
            </Link>
          </nav>

          <form
            noValidate
            onSubmit={(e) => void handleSubmit(e)}
            className="mt-5 space-y-4"
          >
            {isRegister ? (
              <>
                <FormField
                  label="Nome ou apelido"
                  name="display_name"
                  type="text"
                  autoComplete="name"
                  minLength={MIN_NAME_LENGTH}
                  maxLength={MAX_NAME_LENGTH}
                  placeholder="Como sua pessoa vai ver seu nome"
                  helperText="Entre 2 e 30 caracteres."
                  value={displayName}
                  onChange={(e) => {
                    setDisplayName(e.target.value);
                    if (fieldErrors.displayName) {
                      setFieldErrors((prev) => ({
                        ...prev,
                        displayName: undefined,
                      }));
                    }
                  }}
                  error={fieldErrors.displayName}
                  disabled={submitting}
                  required
                />

                <FormField
                  label="Fuso horário (opcional)"
                  name="timezone_iana"
                  type="text"
                  autoComplete="off"
                  spellCheck={false}
                  placeholder="America/Sao_Paulo"
                  helperText="Detectado automaticamente no seu aparelho (padrão IANA)."
                  value={timezoneIana}
                  onChange={(e) => {
                    setTimezoneIana(e.target.value);
                    if (fieldErrors.timezoneIana) {
                      setFieldErrors((prev) => ({
                        ...prev,
                        timezoneIana: undefined,
                      }));
                    }
                  }}
                  error={fieldErrors.timezoneIana}
                  disabled={submitting}
                />
              </>
            ) : null}

            <FormField
              label="E-mail"
              name="email"
              type="email"
              inputMode="email"
              autoComplete={isRegister ? 'email' : 'username'}
              autoCapitalize="none"
              spellCheck={false}
              placeholder="voce@exemplo.com"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (fieldErrors.email) {
                  setFieldErrors((prev) => ({ ...prev, email: undefined }));
                }
              }}
              error={fieldErrors.email}
              disabled={submitting}
              required
            />

            <FormField
              label={
                isRegister
                  ? 'Senha (mín. 10 caracteres)'
                  : 'Senha'
              }
              name="password"
              type="password"
              autoComplete={isRegister ? 'new-password' : 'current-password'}
              enablePasswordToggle
              minLength={isRegister ? MIN_PASSWORD_LENGTH : undefined}
              maxLength={MAX_PASSWORD_LENGTH}
              helperText={
                isRegister
                  ? 'Use uma frase ou senha forte de 10 a 128 caracteres.'
                  : undefined
              }
              value={password}
              onChange={(e) => {
                setPassword(e.target.value);
                if (fieldErrors.password) {
                  setFieldErrors((prev) => ({ ...prev, password: undefined }));
                }
              }}
              error={fieldErrors.password}
              disabled={submitting}
              required
            />

            {isRegister ? (
              <div className="space-y-1.5">
                <label className="min-h-11 flex items-start gap-3 rounded-xl border border-subtle bg-app p-3 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={acceptedPolicies}
                    onChange={(e) => {
                      setAcceptedPolicies(e.target.checked);
                      if (fieldErrors.policies) {
                        setFieldErrors((prev) => ({
                          ...prev,
                          policies: undefined,
                        }));
                      }
                    }}
                    disabled={submitting}
                    aria-invalid={Boolean(fieldErrors.policies) || undefined}
                    className="mt-0.5 h-5 w-5 shrink-0 rounded border-input accent-accent-primary"
                  />
                  <span className="text-sm leading-snug text-primary">
                    Li e concordo com os Termos e o Aviso de Privacidade (dados
                    mínimos, zero rastreadores).
                  </span>
                </label>
                {fieldErrors.policies ? (
                  <p
                    role="alert"
                    className="text-sm font-medium text-danger-text"
                  >
                    {fieldErrors.policies}
                  </p>
                ) : null}
              </div>
            ) : null}

            <div className="flex items-start gap-2 rounded-xl bg-info-bg p-3 text-info-text">
              <Info className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
              <p className="text-xs leading-relaxed">
                Não há recuperação de senha automática nesta versão. Guarde sua
                senha em um gerenciador seguro.
              </p>
            </div>

            {formError ? (
              <div
                role="alert"
                aria-live="assertive"
                className="rounded-xl border border-subtle bg-danger-bg px-3 py-2.5 text-sm font-medium text-danger-text"
              >
                <p>{formError}</p>
                {retryHint ? (
                  <p className="mt-1 text-xs font-normal">{retryHint}</p>
                ) : null}
              </div>
            ) : null}

            <PrimaryButton
              type="submit"
              loading={submitting}
              loadingLabel={isRegister ? 'Criando conta…' : 'Entrando…'}
              offline={!isOnline}
            >
              {isRegister ? 'Criar conta' : 'Entrar'}
            </PrimaryButton>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
