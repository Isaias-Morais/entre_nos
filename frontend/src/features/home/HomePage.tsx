import { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CalendarHeart, History, Shield, Users } from 'lucide-react';
import { useDocumentTitle, useLiveAnnouncer, useRouteFocus } from '@/shared/a11y';
import { getApiErrorMessage, useAuthSession } from '@/shared/api';
import { useServerClock } from '@/shared/clock';
import {
  readOfflineSnapshot,
  saveOfflineSnapshot,
  useOnlineStatus,
} from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  PrimaryButton,
  ReunionBadge24h,
  SecondaryButton,
  StatusBanner,
} from '@/shared/ui';
import { AffectionCard } from './AffectionCard';
import { getHome } from './api';
import { CountdownHero } from './CountdownHero';
import { EditMeetingModal } from './EditMeetingModal';

export function HomePage() {
  useDocumentTitle('Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('/');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const isOnline = useOnlineStatus();
  const { user } = useAuthSession();
  const { announcePolite } = useLiveAnnouncer();

  const [editOpen, setEditOpen] = useState(false);

  const homeQuery = useQuery({
    queryKey: ['home'],
    queryFn: ({ signal }) => getHome(signal),
    enabled: isOnline,
    refetchOnWindowFocus: false,
    staleTime: 10_000,
  });

  const data = homeQuery.data;
  const offlineSnapshot = !isOnline ? readOfflineSnapshot() : null;

  const clock = useServerClock(
    data?.server_now_utc ?? offlineSnapshot?.savedAtUtc ?? null,
    1_000,
  );

  /* Persiste apenas snapshot mínimo não sensível para leitura offline. */
  useEffect(() => {
    if (!data) return;
    saveOfflineSnapshot({
      savedAtUtc: data.server_now_utc,
      state: data.state,
      scheduledForUtc: data.planned_meeting?.scheduled_for_utc ?? null,
      plannedTimeZoneIana: data.planned_meeting?.timezone_iana ?? null,
      daysSinceLast: data.days_since_last,
      lastReunionAtUtc: data.last_reunion_at_utc,
      reunionToday: data.reunion_today,
      isMeetingOverdue: data.is_meeting_overdue,
    });
  }, [data]);

  /* Redireciona para /conectar se online e ainda sem vínculo ativo. */
  useEffect(() => {
    if (isOnline && data && data.state === 'unpaired') {
      navigate('/conectar', { replace: true });
    }
  }, [isOnline, data, navigate]);

  /* Ressincroniza ao voltar para o app ou recuperar conexão. */
  const refetchHome = useCallback(async () => {
    if (!navigator.onLine) return;
    await queryClient.invalidateQueries({ queryKey: ['home'] });
  }, [queryClient]);

  useEffect(() => {
    const handleVisibility = () => {
      if (document.visibilityState === 'visible' && navigator.onLine) {
        void refetchHome();
      }
    };
    const handleOnline = () => {
      void refetchHome();
    };

    document.addEventListener('visibilitychange', handleVisibility);
    window.addEventListener('online', handleOnline);
    return () => {
      document.removeEventListener('visibilitychange', handleVisibility);
      window.removeEventListener('online', handleOnline);
    };
  }, [refetchHome]);

  const effectiveScheduledUtc = isOnline
    ? (data?.planned_meeting?.scheduled_for_utc ?? null)
    : (offlineSnapshot?.scheduledForUtc ?? null);
  const effectivePlannedTz = isOnline
    ? (data?.planned_meeting?.timezone_iana ?? null)
    : (offlineSnapshot?.plannedTimeZoneIana ?? null);
  const effectiveLastReunionUtc = isOnline
    ? (data?.last_reunion_at_utc ?? null)
    : (offlineSnapshot?.lastReunionAtUtc ?? null);
  const effectiveDaysSince = isOnline
    ? (data?.days_since_last ?? clock.getDaysSince(effectiveLastReunionUtc))
    : (offlineSnapshot?.daysSinceLast ?? null);
  const effectiveReunionToday = isOnline
    ? Boolean(data?.reunion_today)
    : Boolean(offlineSnapshot?.reunionToday);
  const effectiveOverdue = isOnline
    ? Boolean(data?.is_meeting_overdue)
    : Boolean(offlineSnapshot?.isMeetingOverdue);

  const countdown = effectiveScheduledUtc
    ? clock.getCountdown(effectiveScheduledUtc)
    : null;

  const isInitialLoading = isOnline && homeQuery.isLoading && !data;

  const statusBanner = (() => {
    if (!isOnline) {
      const savedTime = offlineSnapshot
        ? clock.formatTimeOnly(
            offlineSnapshot.savedAtUtc,
            clock.getLocalTimeZone(),
          )
        : null;
      return (
        <StatusBanner
          variant="offline"
          message={
            savedTime
              ? `Sem conexão · dados de ${savedTime} (somente leitura)`
              : 'Sem conexão · Mostrando o último estado salvo (somente leitura)'
          }
          action={
            <button
              type="button"
              onClick={() => void refetchHome()}
              className="min-h-11 px-2.5 text-xs font-semibold underline underline-offset-2"
            >
              Tentar
            </button>
          }
        />
      );
    }
    if (homeQuery.isError && !data) {
      return (
        <StatusBanner
          variant="danger"
          message={getApiErrorMessage(homeQuery.error)}
          action={
            <button
              type="button"
              onClick={() => void refetchHome()}
              className="min-h-11 px-2.5 text-xs font-semibold underline underline-offset-2"
            >
              Tentar
            </button>
          }
        />
      );
    }
    if (homeQuery.isFetching) {
      return <StatusBanner variant="syncing" message="Atualizando informações…" />;
    }
    const syncedTime = data?.server_now_utc
      ? clock.formatTimeOnly(data.server_now_utc, clock.getLocalTimeZone())
      : null;
    return (
      <StatusBanner
        variant="online"
        message={syncedTime ? `Atualizado às ${syncedTime}` : 'Sincronizado agora'}
      />
    );
  })();

  const openSession = isOnline ? (data?.open_reunion_session ?? null) : null;
  const partnerName = isOnline ? (data?.partner?.display_name ?? null) : null;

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
          <h1
            ref={headingRef}
            className="text-[22px] font-semibold leading-tight tracking-tight text-primary"
          >
            Entre Nós
          </h1>
          <button
            type="button"
            onClick={() => navigate('/privacidade')}
            aria-label="Privacidade e configurações"
            className="min-h-11 min-w-11 inline-flex items-center gap-1.5 rounded-xl border border-input bg-surface px-3 text-sm font-medium text-primary hover:bg-app transition-colors motion-reduce:transition-none"
          >
            <Shield className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Privacidade</span>
          </button>
        </div>
      }
    >
      <div className="flex flex-col gap-4 flex-1">
        {openSession ? (
          <Card variant="info" className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Users className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {openSession.role === 'responder'
                  ? `${partnerName ?? 'Seu par'} iniciou um reencontro`
                  : 'Você tem um reencontro em andamento'}
              </span>
            </div>
            <PrimaryButton onClick={() => navigate('/reencontro')}>
              {openSession.role === 'responder'
                ? 'Responder agora'
                : 'Voltar para confirmação'}
            </PrimaryButton>
          </Card>
        ) : null}

        <CountdownHero
          loading={isInitialLoading}
          scheduledForUtc={effectiveScheduledUtc}
          plannedTimeZoneIana={effectivePlannedTz}
          updatedByLabel={
            isOnline ? (data?.planned_meeting?.updated_by_label ?? null) : null
          }
          partnerDisplayName={partnerName}
          partnerTimeZoneIana={
            isOnline ? (data?.partner?.timezone_iana ?? null) : null
          }
          isMeetingOverdue={effectiveOverdue}
          isOffline={!isOnline}
          countdown={countdown}
          localTimeZone={clock.getLocalTimeZone()}
          isDifferentTimeZone={clock.isDifferentTimeZone}
          formatTimeOnly={clock.formatTimeOnly}
          formatShortDate={clock.formatShortDate}
          onEditDate={() => setEditOpen(true)}
        />

        {/* Bloco complementar: último encontro / 1º uso / badge 24 h */}
        <Card className="space-y-2">
          {effectiveLastReunionUtc ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-medium text-secondary">
                  Último encontro
                </p>
                <ReunionBadge24h visible={effectiveReunionToday} />
              </div>
              <p className="text-lg font-semibold text-primary tabular-nums">
                {effectiveDaysSince === 0
                  ? '0 dias desde o último encontro'
                  : effectiveDaysSince === 1
                    ? '1 dia desde o último encontro'
                    : `${effectiveDaysSince ?? 0} dias desde o último encontro`}
              </p>
              <p className="text-sm text-secondary">
                Registrado em{' '}
                {clock.formatShortDate(
                  effectiveLastReunionUtc,
                  clock.getLocalTimeZone(),
                )}
              </p>
            </>
          ) : (
            <div className="flex items-start gap-3">
              <div
                className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-app text-secondary"
                aria-hidden="true"
              >
                <CalendarHeart className="h-5 w-5" />
              </div>
              <div className="space-y-1 min-w-0">
                <p className="text-base font-semibold text-primary">
                  Aguardando o 1º reencontro
                </p>
                <p className="text-sm leading-relaxed text-secondary">
                  Quando vocês confirmarem juntos pela primeira vez, o registro
                  aparecerá aqui.
                </p>
              </div>
            </div>
          )}
        </Card>

        <AffectionCard
          partnerDisplayName={partnerName}
          isOffline={!isOnline}
          localTimeZone={clock.getLocalTimeZone()}
          formatTimeOnly={clock.formatTimeOnly}
        />

        <div className="mt-auto flex flex-col gap-2 pt-2">
          <PrimaryButton
            onClick={() => navigate('/reencontro')}
            offline={!isOnline}
            offlineLabel="Requer internet"
          >
            Confirmar reencontro
          </PrimaryButton>
          <SecondaryButton onClick={() => navigate('/historico')}>
            <History className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Ver histórico</span>
          </SecondaryButton>
        </div>
      </div>

      <EditMeetingModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        currentMeeting={data?.planned_meeting ?? null}
        defaultTimeZone={user?.timezone_iana ?? null}
        isOffline={!isOnline}
        onSaved={() => {
          announcePolite('Próxima data atualizada.');
          void refetchHome();
        }}
        onConflictResolved={() => {
          void refetchHome();
        }}
      />
    </AppShell>
  );
}
