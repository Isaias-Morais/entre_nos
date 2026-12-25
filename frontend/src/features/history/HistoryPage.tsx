import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowLeft,
  CalendarHeart,
  CheckCheck,
  History,
  Lock,
} from 'lucide-react';
import { useDocumentTitle, useRouteFocus } from '@/shared/a11y';
import { getApiErrorMessage, type ReunionItemResponse } from '@/shared/api';
import {
  computeDaysSince,
  formatUtcDateTime,
  getLocalTimeZone,
} from '@/shared/clock';
import { useOnlineStatus } from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  EmptyState,
  SecondaryButton,
  StatusBanner,
} from '@/shared/ui';
import { getActiveHomeForHistory, getPairReunions } from './api';

const PAGE_SIZE = 20;

function formatIntervalLabel(
  current: ReunionItemResponse,
  older: ReunionItemResponse | undefined,
): string {
  if (!older) {
    return 'Primeiro encontro registrado!';
  }
  const currentMs = Date.parse(current.confirmed_at_utc);
  const olderMs = Date.parse(older.confirmed_at_utc);
  if (!Number.isFinite(currentMs) || !Number.isFinite(olderMs)) {
    return '';
  }
  const days = computeDaysSince(olderMs, currentMs);
  if (days === 0) return 'No mesmo dia do anterior';
  if (days === 1) return '1 dia após o anterior';
  return `${days} dias após o anterior`;
}

export function HistoryPage() {
  useDocumentTitle('Histórico — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('/historico');
  const navigate = useNavigate();
  const isOnline = useOnlineStatus();
  const localTz = getLocalTimeZone();

  const [page, setPage] = useState(1);
  const [accumulatedItems, setAccumulatedItems] = useState<
    ReunionItemResponse[]
  >([]);
  const [hasMore, setHasMore] = useState(false);

  const homeQuery = useQuery({
    queryKey: ['home'],
    queryFn: ({ signal }) => getActiveHomeForHistory(signal),
    enabled: isOnline,
    staleTime: 10_000,
    refetchOnWindowFocus: false,
  });

  const activePairId = homeQuery.data?.pair?.id ?? null;

  const reunionsQuery = useQuery({
    queryKey: ['pair-reunions', activePairId, page],
    queryFn: ({ signal }) =>
      getPairReunions(activePairId as string, page, PAGE_SIZE, signal),
    enabled: isOnline && Boolean(activePairId),
    refetchOnWindowFocus: false,
  });

  useEffect(() => {
    setPage(1);
    setAccumulatedItems([]);
    setHasMore(false);
  }, [activePairId]);

  useEffect(() => {
    const response = reunionsQuery.data;
    if (!response) return;
    setHasMore(response.has_more);
    setAccumulatedItems((prev) => {
      if (response.page === 1) {
        return response.items;
      }
      const existingIds = new Set(prev.map((item) => item.reunion_id));
      const fresh = response.items.filter(
        (item) => !existingIds.has(item.reunion_id),
      );
      return [...prev, ...fresh];
    });
  }, [reunionsQuery.data]);

  const isLoading =
    isOnline &&
    (homeQuery.isLoading || (Boolean(activePairId) && reunionsQuery.isLoading && page === 1));

  const errorMessage = !isOnline
    ? null
    : homeQuery.isError
      ? getApiErrorMessage(homeQuery.error)
      : reunionsQuery.isError
        ? getApiErrorMessage(reunionsQuery.error)
        : null;

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · O histórico precisa de internet para carregar."
            />
          ) : errorMessage ? (
            <StatusBanner variant="danger" message={errorMessage} />
          ) : null}
          <ColdStartNotice />
        </div>
      }
      header={
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => navigate('/')}
            aria-label="Voltar para o início"
            className="min-h-11 min-w-11 -ml-2 inline-flex items-center justify-center rounded-xl text-primary hover:bg-surface transition-colors motion-reduce:transition-none"
          >
            <ArrowLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <h1
            ref={headingRef}
            className="text-[22px] font-semibold leading-tight tracking-tight text-primary"
          >
            Histórico
          </h1>
        </div>
      }
    >
      <div className="flex flex-col gap-4 flex-1">
        <Card variant="info" className="flex items-start gap-3">
          <Lock className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="space-y-0.5 text-sm leading-relaxed">
            <p className="font-semibold">Registro fixo</p>
            <p>
              Enquanto o vínculo está ativo, o histórico de encontros confirmados
              não é alterado.
            </p>
          </div>
        </Card>

        {isLoading ? (
          <div className="space-y-3" aria-busy="true" aria-label="Carregando histórico">
            <Card className="h-24 animate-pulse motion-reduce:animate-none bg-surface" >
              <div className="h-4 w-36 rounded bg-app" />
              <div className="mt-3 h-4 w-48 rounded bg-app" />
            </Card>
            <Card className="h-24 animate-pulse motion-reduce:animate-none bg-surface" >
              <div className="h-4 w-32 rounded bg-app" />
              <div className="mt-3 h-4 w-44 rounded bg-app" />
            </Card>
          </div>
        ) : homeQuery.data?.state === 'unpaired' ? (
          <EmptyState
            icon={<History className="h-6 w-6" />}
            title="Sem vínculo ativo"
            description="Conecte-se com sua pessoa para começar a registrar encontros ou consulte seus vínculos anteriores."
            action={
              <SecondaryButton onClick={() => navigate('/vinculos-anteriores')}>
                Vínculos anteriores
              </SecondaryButton>
            }
          />
        ) : accumulatedItems.length === 0 && !errorMessage && isOnline ? (
          <EmptyState
            icon={<CalendarHeart className="h-6 w-6" />}
            title="Aguardando o 1º reencontro"
            description="Quando vocês confirmarem juntos pela primeira vez, o registro aparecerá aqui."
          />
        ) : accumulatedItems.length > 0 ? (
          <ol className="space-y-3" aria-label="Lista de reencontros">
            {accumulatedItems.map((item, index) => {
              const older = accumulatedItems[index + 1];
              const isLastKnownItem = index === accumulatedItems.length - 1;
              const intervalText =
                !isLastKnownItem || !hasMore
                  ? formatIntervalLabel(item, older)
                  : '';

              return (
                <li key={item.reunion_id}>
                  <Card className="space-y-2">
                    <p className="text-base font-semibold text-primary tabular-nums">
                      {formatUtcDateTime(item.confirmed_at_utc, {
                        timeZone: localTz,
                      })}
                    </p>
                    <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
                      <span
                        className={
                          item.origin_type === 'PLANNED'
                            ? 'rounded-full bg-info-bg px-2.5 py-1 text-info-text'
                            : 'rounded-full bg-badge-today-bg px-2.5 py-1 text-badge-today-text'
                        }
                      >
                        {item.origin_type === 'PLANNED'
                          ? 'Planejado'
                          : 'Surpresa'}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-success-bg px-2.5 py-1 text-success-text">
                        <CheckCheck
                          className="h-3.5 w-3.5 shrink-0"
                          aria-hidden="true"
                        />
                        <span>pelos dois</span>
                      </span>
                    </div>
                    {intervalText ? (
                      <p className="text-sm text-secondary">{intervalText}</p>
                    ) : null}
                  </Card>
                </li>
              );
            })}
          </ol>
        ) : null}

        {hasMore && isOnline ? (
          <SecondaryButton
            loading={reunionsQuery.isFetching}
            loadingLabel="Carregando…"
            onClick={() => setPage((prev) => prev + 1)}
          >
            Carregar mais encontros
          </SecondaryButton>
        ) : null}

        <div className="mt-auto pt-3">
          <SecondaryButton onClick={() => navigate('/vinculos-anteriores')}>
            Vínculos anteriores
          </SecondaryButton>
        </div>
      </div>
    </AppShell>
  );
}
