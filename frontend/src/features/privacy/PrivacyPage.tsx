import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  Download,
  History,
  LogOut,
  Shield,
  Trash2,
  UserX,
} from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import {
  createIdempotencyKey,
  getApiErrorMessage,
  useAuthSession,
} from '@/shared/api';
import { getLocalTimeZone, isValidTimeZone } from '@/shared/clock';
import {
  clearOfflineSnapshot,
  unsubscribeBrowserPush,
  useOnlineStatus,
} from '@/shared/pwa';
import { ThemeSelector } from '@/shared/theme';
import {
  AppShell,
  Card,
  ColdStartNotice,
  ConfirmDialog2Step,
  FormField,
  PrimaryButton,
  SecondaryButton,
  StatusBanner,
} from '@/shared/ui';
import {
  deleteAccount,
  endPair,
  exportPrivacyData,
  getHomeForPrivacy,
  logoutAccount,
  removePushSubscription,
  updateProfile,
} from './api';
import { NotificationsCard } from './NotificationsCard';
import { PRIVACY_TIMEZONE_OPTIONS } from './timezones';

export function PrivacyPage() {
  useDocumentTitle('Privacidade — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('/privacidade');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isOnline = useOnlineStatus();
  const { user, setUser, clearSession } = useAuthSession();
  const { announcePolite, announceAssertive } = useLiveAnnouncer();

  const tzSelectId = useId();

  const [displayName, setDisplayName] = useState(user?.display_name ?? '');
  const [timeZone, setTimeZone] = useState(
    user?.timezone_iana ?? getLocalTimeZone(),
  );
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSaved, setProfileSaved] = useState(false);

  const [loggingOut, setLoggingOut] = useState(false);

  const [exporting, setExporting] = useState(false);
  const [exportDone, setExportDone] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const [endDialogOpen, setEndDialogOpen] = useState(false);
  const [endingPair, setEndingPair] = useState(false);
  const [endError, setEndError] = useState<string | null>(null);
  const endIdempotencyKeyRef = useRef<string | null>(null);

  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deletingAccount, setDeletingAccount] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const deleteIdempotencyKeyRef = useRef<string | null>(null);

  useEffect(() => {
    if (!user) return;
    setDisplayName(user.display_name);
    setTimeZone(user.timezone_iana ?? getLocalTimeZone());
  }, [user]);

  const homeQuery = useQuery({
    queryKey: ['home'],
    queryFn: ({ signal }) => getHomeForPrivacy(signal),
    enabled: isOnline,
    staleTime: 10_000,
    refetchOnWindowFocus: false,
  });

  const activePair =
    homeQuery.data?.state === 'active' ? homeQuery.data.pair : null;
  const hasOpenReunion = Boolean(homeQuery.data?.open_reunion_session);

  const timezoneList = PRIVACY_TIMEZONE_OPTIONS.some(
    (option) => option.value === timeZone,
  )
    ? PRIVACY_TIMEZONE_OPTIONS
    : [{ value: timeZone, label: `${timeZone} (atual)` }, ...PRIVACY_TIMEZONE_OPTIONS];

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate(activePair ? '/' : '/conectar');
    }
  };

  const handleSaveProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = displayName.trim();
    if (trimmed.length < 2 || trimmed.length > 30) {
      setProfileError('Informe um nome ou apelido entre 2 e 30 caracteres.');
      return;
    }
    if (!isValidTimeZone(timeZone)) {
      setProfileError('Escolha um fuso horário válido.');
      return;
    }

    setProfileSaving(true);
    setProfileError(null);
    setProfileSaved(false);
    try {
      const response = await updateProfile({
        display_name: trimmed,
        timezone_iana: timeZone,
      });
      setUser(response.user);
      setProfileSaved(true);
      announcePolite('Perfil atualizado.');
      void queryClient.invalidateQueries({ queryKey: ['home'] });
    } catch (err) {
      setProfileError(getApiErrorMessage(err));
    } finally {
      setProfileSaving(false);
    }
  };

  const handleLogout = async () => {
    setLoggingOut(true);
    try {
      const endpoint = await unsubscribeBrowserPush();
      if (isOnline && endpoint) {
        await removePushSubscription(endpoint).catch(() => undefined);
      }
      if (isOnline) {
        await logoutAccount();
      }
    } catch {
      // Mesmo se o servidor já tiver encerrado a sessão, limpa o estado local.
    } finally {
      await clearSession();
      queryClient.clear();
      setLoggingOut(false);
      navigate('/entrar', { replace: true });
    }
  };

  const handleExport = async () => {
    setExporting(true);
    setExportError(null);
    setExportDone(false);
    try {
      const { blob, filename } = await exportPrivacyData();
      const objectUrl = URL.createObjectURL(blob);
      try {
        const anchor = document.createElement('a');
        anchor.href = objectUrl;
        anchor.download = filename;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
      } finally {
        URL.revokeObjectURL(objectUrl);
      }
      setExportDone(true);
      announcePolite('Arquivo JSON baixado.');
    } catch (err) {
      const message = getApiErrorMessage(err);
      setExportError(message);
      announceAssertive(message);
    } finally {
      setExporting(false);
    }
  };

  const handleConfirmEndPair = async () => {
    if (!activePair) return;
    if (!endIdempotencyKeyRef.current) {
      endIdempotencyKeyRef.current = createIdempotencyKey();
    }

    setEndingPair(true);
    setEndError(null);
    try {
      await endPair(activePair.id, endIdempotencyKeyRef.current);
      endIdempotencyKeyRef.current = null;
      clearOfflineSnapshot();
      await queryClient.invalidateQueries({ queryKey: ['home'] });
      await queryClient.invalidateQueries({ queryKey: ['previous-pairs'] });
      setEndDialogOpen(false);
      announcePolite('Vínculo encerrado.');
      navigate('/conectar', { replace: true });
    } catch (err) {
      setEndError(getApiErrorMessage(err));
    } finally {
      setEndingPair(false);
    }
  };

  const handleConfirmDeleteAccount = async (currentPassword: string) => {
    if (!deleteIdempotencyKeyRef.current) {
      deleteIdempotencyKeyRef.current = createIdempotencyKey();
    }

    setDeletingAccount(true);
    setDeleteError(null);
    try {
      await deleteAccount(
        {
          current_password: currentPassword,
          confirm_irreversible: true,
        },
        deleteIdempotencyKeyRef.current,
      );
      deleteIdempotencyKeyRef.current = null;
      setDeleteDialogOpen(false);
      await clearSession();
      queryClient.clear();
      navigate('/entrar', { replace: true });
    } catch (err) {
      setDeleteError(getApiErrorMessage(err));
    } finally {
      setDeletingAccount(false);
    }
  };

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · Ações de conta e dados exigem internet."
            />
          ) : null}
          <ColdStartNotice />
        </div>
      }
      header={
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleBack}
            aria-label="Voltar"
            className="min-h-11 min-w-11 -ml-2 inline-flex items-center justify-center rounded-xl text-primary hover:bg-surface transition-colors motion-reduce:transition-none"
          >
            <ArrowLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <h1
            ref={headingRef}
            className="text-[22px] font-semibold leading-tight tracking-tight text-primary"
          >
            Privacidade
          </h1>
        </div>
      }
    >
      <div className="flex flex-col gap-5 pb-6">
        {/* Meu perfil */}
        <Card className="space-y-4">
          <h2 className="text-base font-semibold text-primary">Meu perfil</h2>
          <form onSubmit={handleSaveProfile} className="space-y-3">
            <FormField
              label="Nome ou apelido"
              autoComplete="name"
              minLength={2}
              maxLength={30}
              value={displayName}
              onChange={(event) => {
                setDisplayName(event.target.value);
                if (profileSaved) setProfileSaved(false);
                if (profileError) setProfileError(null);
              }}
              disabled={profileSaving || !isOnline}
              error={profileError}
              helperText="De 2 a 30 caracteres."
            />

            <div className="space-y-1.5">
              <label
                htmlFor={tzSelectId}
                className="block text-sm font-medium text-primary"
              >
                Meu fuso horário
              </label>
              <select
                id={tzSelectId}
                value={timeZone}
                onChange={(event) => {
                  setTimeZone(event.target.value);
                  if (profileSaved) setProfileSaved(false);
                }}
                disabled={profileSaving || !isOnline}
                className="min-h-11 w-full rounded-xl border border-input bg-surface px-3 py-2.5 text-base text-primary disabled:opacity-65"
              >
                {timezoneList.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            {profileSaved ? (
              <p
                role="status"
                aria-live="polite"
                className="text-sm font-medium text-success-text"
              >
                Perfil salvo com sucesso.
              </p>
            ) : null}

            <SecondaryButton
              type="submit"
              loading={profileSaving}
              loadingLabel="Salvando…"
              disabled={!isOnline}
            >
              {isOnline ? 'Salvar perfil' : 'Requer internet'}
            </SecondaryButton>
          </form>

          <div className="pt-2 border-t border-subtle">
            <SecondaryButton
              onClick={() => void handleLogout()}
              loading={loggingOut}
              loadingLabel="Saindo…"
            >
              <LogOut className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Sair da conta</span>
            </SecondaryButton>
          </div>
        </Card>

        {/* Aparência */}
        <Card className="space-y-3">
          <h2 className="text-base font-semibold text-primary">Aparência</h2>
          <ThemeSelector />
        </Card>

        {/* Notificações de carinho (Web Push efêmero) */}
        <NotificationsCard isOnline={isOnline} />

        {/* Privacidade e seus dados (≤ 1 tela) */}
        <Card className="space-y-3">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 shrink-0 text-secondary" aria-hidden="true" />
            <h2 className="text-base font-semibold text-primary">
              Privacidade e seus dados
            </h2>
          </div>
          <ul className="list-disc pl-5 space-y-1.5 text-sm leading-relaxed text-secondary">
            <li>Sem rastreadores, sem GPS e sem &ldquo;último acesso&rdquo;.</li>
            <li>Chaves anti-duplicação: 48 h.</li>
            <li>Sessões expiradas: 7 d após expiração (login ativo até 14 d).</li>
            <li>Convites e sessões encerradas: 30 d.</li>
            <li>Cópias de segurança criptografadas: até 14 d.</li>
          </ul>
          <SecondaryButton onClick={() => navigate('/vinculos-anteriores')}>
            <History className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Vínculos anteriores</span>
          </SecondaryButton>
        </Card>

        {/* Cartão 1: Exportar meus dados (JSON) */}
        <Card variant="info" className="space-y-3">
          <div className="space-y-1">
            <h2 className="text-base font-semibold">
              1. Exportar meus dados (JSON)
            </h2>
            <p className="text-sm leading-relaxed">
              Baixa uma cópia dos seus dados. Não apaga nada da sua conta.
            </p>
          </div>
          {exportError ? (
            <p role="alert" className="text-sm font-medium text-danger-text">
              {exportError}
            </p>
          ) : null}
          {exportDone ? (
            <p
              role="status"
              aria-live="polite"
              className="text-sm font-medium"
            >
              Guarde em local seguro; o arquivo salvo está em texto legível.
            </p>
          ) : null}
          <SecondaryButton
            onClick={() => void handleExport()}
            loading={exporting}
            loadingLabel="Gerando arquivo…"
            disabled={!isOnline}
          >
            <Download className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{isOnline ? 'Baixar arquivo JSON' : 'Requer internet'}</span>
          </SecondaryButton>
        </Card>

        {/* Cartão 2: Encerrar vínculo (separado, warning) */}
        {activePair ? (
          <Card variant="warning" className="space-y-3">
            <div className="space-y-1">
              <h2 className="text-base font-semibold">2. Encerrar vínculo</h2>
              <p className="text-sm leading-relaxed">
                Desconecta vocês dois. As contas seguem ativas e o histórico fica
                em modo somente leitura.
              </p>
            </div>
            <SecondaryButton
              onClick={() => {
                setEndError(null);
                endIdempotencyKeyRef.current = null;
                setEndDialogOpen(true);
              }}
              disabled={!isOnline}
            >
              <UserX className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{isOnline ? 'Encerrar vínculo' : 'Requer internet'}</span>
            </SecondaryButton>
          </Card>
        ) : null}

        {/* Cartão 3: Excluir minha conta (separado e afastado no fim) */}
        <div className="pt-4">
          <Card variant="danger" className="space-y-3">
            <div className="space-y-1">
              <h2 className="text-base font-semibold">
                {activePair ? '3. Excluir minha conta' : '2. Excluir minha conta'}
              </h2>
              <p className="text-sm leading-relaxed">
                Ação irreversível: seus dados pessoais são removidos e
                anonimizados; se os dois excluírem, tudo é apagado.
              </p>
            </div>
            <PrimaryButton
              variant="danger"
              onClick={() => {
                setDeleteError(null);
                deleteIdempotencyKeyRef.current = null;
                setDeleteDialogOpen(true);
              }}
              offline={!isOnline}
              offlineLabel="Requer internet"
            >
              <Trash2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Excluir minha conta</span>
            </PrimaryButton>
          </Card>
        </div>
      </div>

      {/* Diálogo 2 passos — Encerrar vínculo */}
      <ConfirmDialog2Step
        open={endDialogOpen}
        onClose={() => {
          if (endingPair) return;
          setEndDialogOpen(false);
          setEndError(null);
        }}
        tone="warning"
        title="Quer mesmo encerrar este vínculo?"
        summary={
          <>
            <p>
              Vocês deixam de compartilhar datas e confirmações imediatamente.
              Qualquer sessão de reencontro aberta será cancelada.
            </p>
            <p>
              As duas contas continuam ativas e os encontros já confirmados ficam
              em &ldquo;Vínculos anteriores&rdquo; (somente leitura).
            </p>
            {hasOpenReunion ? (
              <p className="font-semibold text-warning-text">
                Atenção: existe uma sessão de reencontro aberta agora e ela será
                cancelada automaticamente.
              </p>
            ) : null}
          </>
        }
        step1ContinueLabel="Continuar"
        step2Title="Confirmar encerramento do vínculo"
        step2Description="Após encerrar, será necessário um novo convite para conectar novamente."
        confirmLabel="Encerrar vínculo agora"
        submitting={endingPair}
        offline={!isOnline}
        error={endError}
        onConfirm={() => void handleConfirmEndPair()}
      />

      {/* Diálogo 2 passos — Excluir conta (com atalho de exportação + senha atual) */}
      <ConfirmDialog2Step
        open={deleteDialogOpen}
        onClose={() => {
          if (deletingAccount) return;
          setDeleteDialogOpen(false);
          setDeleteError(null);
        }}
        tone="danger"
        title="Excluir sua conta permanentemente?"
        summary={
          <>
            <p>
              <strong>Exclusão unilateral:</strong> seus dados pessoais (nome,
              e-mail, fuso e acesso) serão apagados de forma irreversível. Para
              preservar a memória da outra pessoa, apenas as datas dos encontros
              já confirmados permanecem como &ldquo;Parceiro anterior&rdquo;.
            </p>
            <p>
              <strong>Exclusão bilateral:</strong> como não restará nenhuma conta
              ativa nesse vínculo, todos os dados e registros serão apagados
              definitivamente. Cópias de segurança criptografadas são
              sobrescritas automaticamente em até 14 dias.
            </p>
          </>
        }
        beforeConfirmSlot={
          <div className="space-y-2">
            <SecondaryButton
              onClick={() => void handleExport()}
              loading={exporting}
              loadingLabel="Gerando arquivo…"
              disabled={!isOnline}
            >
              <Download className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Baixar meus dados (JSON) antes de excluir</span>
            </SecondaryButton>
            {exportDone ? (
              <p role="status" aria-live="polite" className="text-xs text-secondary">
                Guarde em local seguro; o arquivo salvo está em texto legível.
              </p>
            ) : null}
            {exportError ? (
              <p role="alert" className="text-xs font-medium text-danger-text">
                {exportError}
              </p>
            ) : null}
          </div>
        }
        step1ContinueLabel="Continuar para confirmação"
        step2Title="Confirme com sua senha atual"
        step2Description="Esta ação não pode ser desfeita. Sua sessão será encerrada imediatamente."
        requirePassword
        passwordLabel="Senha atual"
        confirmLabel="Excluir definitivamente"
        submitting={deletingAccount}
        offline={!isOnline}
        error={deleteError}
        onConfirm={(currentPassword) =>
          void handleConfirmDeleteAccount(currentPassword)
        }
      />
    </AppShell>
  );
}
