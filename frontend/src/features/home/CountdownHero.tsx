import { Calendar, Clock, Pencil } from 'lucide-react';
import type { CountdownParts } from '@/shared/clock';
import { Card, PrimaryButton, SecondaryButton } from '@/shared/ui';
import { extractShortCityFromTimeZone } from './timezones';

export interface CountdownHeroProps {
  loading: boolean;
  scheduledForUtc: string | null;
  plannedTimeZoneIana: string | null;
  updatedByLabel: string | null;
  partnerDisplayName: string | null;
  partnerTimeZoneIana: string | null;
  isMeetingOverdue: boolean;
  isOffline: boolean;
  countdown: CountdownParts | null;
  localTimeZone: string;
  isDifferentTimeZone: (otherTz: string | null | undefined) => boolean;
  formatTimeOnly: (isoUtc: string | null | undefined, timeZone?: string | null) => string;
  formatShortDate: (isoUtc: string | null | undefined, timeZone?: string | null) => string;
  onEditDate: () => void;
}

function padTwo(value: number): string {
  return String(value).padStart(2, '0');
}

export function CountdownHero({
  loading,
  scheduledForUtc,
  plannedTimeZoneIana,
  updatedByLabel,
  partnerDisplayName,
  partnerTimeZoneIana,
  isMeetingOverdue,
  isOffline,
  countdown,
  localTimeZone,
  isDifferentTimeZone,
  formatTimeOnly,
  formatShortDate,
  onEditDate,
}: CountdownHeroProps) {
  if (loading) {
    return (
      <Card
        className="min-h-[220px] flex flex-col justify-between gap-4"
        aria-busy="true"
        aria-label="Carregando próxima data"
      >
        <div className="space-y-3 animate-pulse motion-reduce:animate-none">
          <div className="h-4 w-24 rounded bg-app" />
          <div className="h-11 w-44 rounded-lg bg-app" />
          <div className="h-5 w-32 rounded bg-app" />
          <div className="h-4 w-48 rounded bg-app" />
        </div>
        <div className="h-11 w-full rounded-xl bg-app" />
      </Card>
    );
  }

  /* Estado 2: sem próxima data marcada */
  if (!scheduledForUtc) {
    return (
      <Card className="min-h-[220px] flex flex-col justify-between gap-5">
        <div className="space-y-2 text-center pt-2">
          <div
            className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-app text-secondary"
            aria-hidden="true"
          >
            <Calendar className="h-5 w-5" />
          </div>
          <h2 className="text-lg font-semibold leading-snug text-primary">
            Sem próxima data marcada
          </h2>
          <p className="text-sm leading-relaxed text-secondary">
            Quando combinarem o próximo encontro, a contagem aparece aqui para os dois.
          </p>
        </div>

        <PrimaryButton
          onClick={onEditDate}
          offline={isOffline}
          offlineLabel="Requer internet"
        >
          Marcar próximo encontro
        </PrimaryButton>
      </Card>
    );
  }

  const overdue = isMeetingOverdue || (countdown?.isPast ?? false);
  const localTime = formatTimeOnly(scheduledForUtc, localTimeZone);
  const localDate = formatShortDate(scheduledForUtc, localTimeZone);
  const showPartnerTime =
    Boolean(partnerDisplayName) &&
    Boolean(partnerTimeZoneIana) &&
    isDifferentTimeZone(partnerTimeZoneIana);
  const partnerTime = showPartnerTime
    ? formatTimeOnly(scheduledForUtc, partnerTimeZoneIana)
    : '';
  const partnerCity = partnerTimeZoneIana
    ? extractShortCityFromTimeZone(partnerTimeZoneIana)
    : '';
  const showPlannedTzNote =
    Boolean(plannedTimeZoneIana) &&
    isDifferentTimeZone(plannedTimeZoneIana) &&
    plannedTimeZoneIana !== partnerTimeZoneIana;
  const authorLabel =
    updatedByLabel && updatedByLabel.trim().length > 0
      ? updatedByLabel
      : 'Parceiro anterior';

  /* Estado 3: data planejada ultrapassada (nunca encerra nem registra sozinho) */
  if (overdue) {
    return (
      <Card
        variant="warning"
        className="min-h-[220px] flex flex-col justify-between gap-4"
      >
        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 text-sm font-semibold">
            <Calendar className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Data prevista já passou</span>
          </div>
          <p className="text-sm leading-relaxed">
            Não encerramos a contagem sozinhos. Quando estiverem juntos, confirmem o
            reencontro — ou atualizem a próxima data.
          </p>
          <div className="pt-1 text-sm space-y-0.5 tabular-nums">
            <p className="font-medium">
              Previsto para {localDate} · {localTime} no seu horário
            </p>
            {showPartnerTime && partnerDisplayName ? (
              <p>
                {partnerTime} p/ {partnerDisplayName} ({partnerCity})
              </p>
            ) : null}
            <p className="text-xs opacity-90">Atualizado por {authorLabel}</p>
          </div>
        </div>

        <SecondaryButton onClick={onEditDate} disabled={isOffline}>
          <Pencil className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{isOffline ? 'Requer internet' : 'Editar data'}</span>
        </SecondaryButton>
      </Card>
    );
  }

  /* Estado 1: data futura com contagem tabular-nums */
  const days = countdown?.days ?? 0;
  const hours = countdown?.hours ?? 0;
  const minutes = countdown?.minutes ?? 0;
  const daysLabel = days === 1 ? 'dia' : 'dias';

  return (
    <Card className="min-h-[220px] flex flex-col justify-between gap-4">
      <div className="space-y-2 text-center">
        <p className="text-sm font-medium text-secondary">Faltam</p>
        <p className="text-[44px] font-bold leading-none tracking-tight text-primary tabular-nums">
          {days} {daysLabel}
        </p>
        <p className="text-base font-medium text-secondary tabular-nums">
          {padTwo(hours)} h · {padTwo(minutes)} min
        </p>

        <div className="pt-2 space-y-1 text-sm text-secondary">
          <p className="inline-flex items-center justify-center gap-1.5 font-medium text-primary tabular-nums">
            <Clock className="h-4 w-4 shrink-0 text-secondary" aria-hidden="true" />
            <span>
              {localDate} · {localTime} no seu horário
            </span>
          </p>
          {showPartnerTime && partnerDisplayName ? (
            <p className="tabular-nums">
              {partnerTime} p/ {partnerDisplayName} ({partnerCity})
            </p>
          ) : null}
          {showPlannedTzNote && plannedTimeZoneIana ? (
            <p className="text-xs">
              Marcado no fuso {extractShortCityFromTimeZone(plannedTimeZoneIana)}
            </p>
          ) : null}
          <p className="text-xs text-secondary pt-0.5">
            Atualizado por {authorLabel}
          </p>
        </div>
      </div>

      <SecondaryButton onClick={onEditDate} disabled={isOffline}>
        <Pencil className="h-4 w-4 shrink-0" aria-hidden="true" />
        <span>{isOffline ? 'Requer internet' : 'Editar data'}</span>
      </SecondaryButton>
    </Card>
  );
}
