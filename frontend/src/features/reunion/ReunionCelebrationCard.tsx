import { Link } from 'react-router';
import { CalendarCheck2, CheckCheck } from 'lucide-react';
import type { ReunionOriginType } from '@/shared/api';
import { formatUtcDateTime } from '@/shared/clock';
import {
  Card,
  PrimaryButton,
  ReunionBadge24h,
  SecondaryButton,
} from '@/shared/ui';

export interface ReunionCelebrationCardProps {
  confirmedAtUtc: string;
  originType: ReunionOriginType;
  nextMeetingCleared: boolean;
  preservedNextMeetingAtUtc: string | null;
  timeZone?: string | null;
  onGoHistory?: () => void;
  onGoHome?: () => void;
}

export function ReunionCelebrationCard({
  confirmedAtUtc,
  originType,
  nextMeetingCleared,
  preservedNextMeetingAtUtc,
  timeZone,
  onGoHistory,
  onGoHome,
}: ReunionCelebrationCardProps) {
  const formattedConfirmedAt = formatUtcDateTime(confirmedAtUtc, {
    timeZone,
  });
  const formattedPreserved = preservedNextMeetingAtUtc
    ? formatUtcDateTime(preservedNextMeetingAtUtc, { timeZone })
    : '';

  let outcomeMessage: string;
  if (originType === 'SURPRISE' && preservedNextMeetingAtUtc) {
    outcomeMessage =
      'Esse momento já está no histórico de vocês. Como o próximo encontro marcado está a mais de 48 horas, mantivemos essa data combinada.';
  } else if (originType === 'PLANNED' && nextMeetingCleared) {
    outcomeMessage =
      'Vocês confirmaram juntos! Quando quiserem, é só marcar uma nova data.';
  } else if (preservedNextMeetingAtUtc) {
    outcomeMessage =
      'Esse momento já está no histórico de vocês. Como o próximo encontro marcado está a mais de 48 horas, mantivemos essa data combinada.';
  } else if (originType === 'SURPRISE') {
    outcomeMessage =
      'Que bom! Esse reencontro surpresa já está salvo no histórico de vocês.';
  } else {
    outcomeMessage =
      'Vocês confirmaram juntos! Quando quiserem, é só marcar uma nova data.';
  }

  return (
    <Card className="space-y-5 text-center">
      <div className="flex flex-col items-center gap-3">
        <div
          className="flex h-14 w-14 items-center justify-center rounded-full bg-success-bg text-success-text"
          aria-hidden="true"
        >
          <CheckCheck className="h-7 w-7" />
        </div>
        <ReunionBadge24h />
        <h2 className="text-xl font-bold leading-snug text-primary">
          Reencontro confirmado pelos dois!
        </h2>
        {formattedConfirmedAt ? (
          <p className="text-sm font-medium text-secondary tabular-nums">
            Registrado em {formattedConfirmedAt}.
          </p>
        ) : null}
      </div>

      <p className="text-base leading-relaxed text-primary">{outcomeMessage}</p>

      {formattedPreserved ? (
        <div className="flex items-center justify-center gap-2 rounded-xl bg-info-bg px-3 py-2.5 text-sm font-medium text-info-text tabular-nums">
          <CalendarCheck2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Próximo encontro mantido: {formattedPreserved}</span>
        </div>
      ) : null}

      <div className="flex flex-col gap-2 pt-1">
        {onGoHistory ? (
          <PrimaryButton onClick={onGoHistory}>Ver no histórico</PrimaryButton>
        ) : (
          <Link
            to="/historico"
            className="min-h-12 min-w-11 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-accent-primary px-4 py-3 text-base font-semibold text-on-accent transition-colors hover:bg-accent-primary-hover motion-reduce:transition-none"
          >
            Ver no histórico
          </Link>
        )}

        {onGoHome ? (
          <SecondaryButton onClick={onGoHome}>Ir para o início</SecondaryButton>
        ) : (
          <Link
            to="/"
            className="min-h-11 min-w-11 w-full inline-flex items-center justify-center gap-2 rounded-xl border border-input bg-surface px-4 py-2.5 text-sm font-semibold text-primary transition-colors hover:bg-app motion-reduce:transition-none"
          >
            Ir para o início
          </Link>
        )}
      </div>
    </Card>
  );
}
