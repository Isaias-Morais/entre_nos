import { useNavigate } from 'react-router';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, History, Lock } from 'lucide-react';
import { useDocumentTitle, useRouteFocus } from '@/shared/a11y';
import { getApiErrorMessage, type PreviousPairItem } from '@/shared/api';
import { formatUtcShortDate, getLocalTimeZone } from '@/shared/clock';
import { useOnlineStatus } from '@/shared/pwa';
import {
  AppShell,
  Card,
  ColdStartNotice,
  EmptyState,
  StatusBanner,
} from '@/shared/ui';
import { getPairReunions, getPreviousPairs } from './api';

function formatMonthYear(
  isoUtc: string | null | undefined,
  timeZone: string,
): string {
  if (!isoUtc) return '';
  const ms = Date.parse(isoUtc);
  if (!Number.isFinite(ms)) return '';
  try {
    return new Intl.DateTimeFormat('pt-BR', {
      month: 'short',
      year: 'numeric',
      timeZone,
    })
      .format(new Date(ms))
      .replace('.', '');
  } catch {
    return '';
  }
}

interface PreviousPairCardProps {
  pair: PreviousPairItem;
  localTz: string;
  isOnline: boolean;
}

function PreviousPairCard({ pair, localTz, isOnline }: PreviousPairCardProps) {
  const reunionsQuery = useQuery({
    queryKey: ['previous-pair-reunions', pair.pair_id],
    queryFn: ({ signal }) => getPairReunions(pair.pair_id, 1, 50, signal),
    enabled: isOnline,
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });

  const displayName = pair.is_partner_anonymized
    ? 'Parceiro anterior'
    : pair.partner_display_name || 'Parceiro anterior';
  const startLabel = formatMonthYear(pair.created_at_utc, localTz);
  const endLabel = formatMonthYear(pair.ended_at_utc, localTz);
  const periodLabel =
    startLabel && endLabel ? `${startLabel} – ${endLabel}` : startLabel || endLabel;

  const items = reunionsQuery.data?.items ?? [];

  return (
    <Card className="space-y-3">
      <div className="space-y-1">
        <div className="flex items-start justify-between gap-2">
          <h2 className="text-base font-semibold text-primary break-words min-w-0">
            {displayName}
          </h2>
          <span className="shrink-0 rounded-full bg-app px-2.5 py-0.5 text-xs font-medium text-secondary">
            Encerrado
          </span>
        </div>
        {periodLabel ? (
          <p className="text-sm text-secondary">{periodLabel}</p>
        ) : null}
      </div>

      {reunionsQuery.isLoading ? (
        <p className="text-sm text-secondary">Carregando encontros…</p>
      ) : reunionsQuery.isError ? (
        <p className="text-sm text-danger-text">
          {getApiErrorMessage(reunionsQuery.error)}
        </p>
      ) : items.length === 0 ? (
        <p className="text-sm text-secondary">
          Nenhum reencontro registrado neste vínculo.
        </p>
      ) : (
        <ul className="space-y-2 border-t border-subtle pt-3">
          {items.map((item, idx) => {
            const isFirstEver =
              idx === items.length - 1 && !reunionsQuery.data?.has_more;
            return (
              <li
                key={item.reunion_id}
                className="flex flex-wrap items-center justify-between gap-2 text-sm"
              >
                <span className="text-primary tabular-nums">
                  {formatUtcShortDate(item.confirmed_at_utc, localTz)}
                </span>
                <span className="rounded-full bg-app px-2.5 py-0.5 text-xs font-medium text-secondary">
                  {isFirstEver
                    ? '1º encontro'
                    : item.origin_type === 'PLANNED'
                      ? 'Planejado'
                      : 'Surpresa'}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

export function PreviousPairsPage() {
  useDocumentTitle('Vínculos anteriores — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('/vinculos-anteriores');
  const navigate = useNavigate();
  const isOnline = useOnlineStatus();
  const localTz = getLocalTimeZone();

  const pairsQuery = useQuery({
    queryKey: ['previous-pairs'],
    queryFn: ({ signal }) => getPreviousPairs(1, 50, signal),
    enabled: isOnline,
    refetchOnWindowFocus: false,
  });

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate('/privacidade');
    }
  };

  const pairs = pairsQuery.data?.items ?? [];

  return (
    <AppShell
      banner={
        <div className="space-y-2">
          {!isOnline ? (
            <StatusBanner
              variant="offline"
              message="Sem conexão · Conecte-se para consultar vínculos anteriores."
            />
          ) : pairsQuery.isError ? (
            <StatusBanner
              variant="danger"
              message={getApiErrorMessage(pairsQuery.error)}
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
            Vínculos anteriores
          </h1>
        </div>
      }
    >
      <div className="flex flex-col gap-4 flex-1">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-info-bg px-3 py-1 text-xs font-semibold text-info-text">
            <Lock className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Somente leitura</span>
          </span>
        </div>

        {isOnline && pairsQuery.isLoading ? (
          <div
            className="space-y-3"
            aria-busy="true"
            aria-label="Carregando vínculos anteriores"
          >
            <Card className="h-28 animate-pulse motion-reduce:animate-none">
              <div className="h-4 w-40 rounded bg-app" />
              <div className="mt-3 h-4 w-28 rounded bg-app" />
            </Card>
          </div>
        ) : pairs.length === 0 && !pairsQuery.isError && isOnline ? (
          <EmptyState
            icon={<History className="h-6 w-6" />}
            title="Nenhum vínculo anterior"
            description="Quando um vínculo for encerrado, os encontros já confirmados ficam guardados aqui apenas para leitura."
          />
        ) : (
          <div className="space-y-3">
            {pairs.map((pair) => (
              <PreviousPairCard
                key={pair.pair_id}
                pair={pair}
                localTz={localTz}
                isOnline={isOnline}
              />
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
