export const QR_VISUAL_TTL_SECONDS = 20;
export const REUNION_POLL_INTERVAL_MS = 2500;
export const REUNION_POLL_BACKOFF_MS = [3000, 5000, 8000] as const;

export interface ReunionPollIntervalParams {
  status: string | null | undefined;
  isDocumentHidden: boolean;
  consecutiveErrors: number;
}

/**
 * Calcula o intervalo de polling da sessão ativa (`CHALLENGE_OPEN`).
 * Pausa em aba oculta ou quando a sessão sai de `CHALLENGE_OPEN`.
 */
export function getReunionPollInterval({
  status,
  isDocumentHidden,
  consecutiveErrors,
}: ReunionPollIntervalParams): number | false {
  if (status !== 'CHALLENGE_OPEN' || isDocumentHidden) {
    return false;
  }
  if (consecutiveErrors <= 0) {
    return REUNION_POLL_INTERVAL_MS;
  }
  const index = Math.min(
    consecutiveErrors - 1,
    REUNION_POLL_BACKOFF_MS.length - 1,
  );
  return REUNION_POLL_BACKOFF_MS[index] ?? 8000;
}

/**
 * Segundos restantes do ciclo visual de 20 s do QR Code (clamp 0..20).
 * Nunca expõe os 5 s de grace server-side.
 */
export function computeQrRemainingSeconds(
  qrVisualExpiresAtUtc: string | null | undefined,
  nowMs: number | null,
): number {
  if (!qrVisualExpiresAtUtc || nowMs === null || !Number.isFinite(nowMs)) {
    return 0;
  }
  const expiresMs = Date.parse(qrVisualExpiresAtUtc);
  if (!Number.isFinite(expiresMs)) {
    return 0;
  }
  const diffSeconds = Math.ceil((expiresMs - nowMs) / 1000);
  if (diffSeconds <= 0) return 0;
  if (diffSeconds > QR_VISUAL_TTL_SECONDS) return QR_VISUAL_TTL_SECONDS;
  return diffSeconds;
}

/**
 * Formata tempo restante da sessão de 3 min em `mm:ss` (`tabular-nums`).
 */
export function formatSessionCountdown(
  expiresAtUtc: string | null | undefined,
  nowMs: number | null,
): string {
  if (!expiresAtUtc || nowMs === null || !Number.isFinite(nowMs)) {
    return '00:00';
  }
  const expiresMs = Date.parse(expiresAtUtc);
  if (!Number.isFinite(expiresMs)) {
    return '00:00';
  }
  const totalSeconds = Math.max(0, Math.floor((expiresMs - nowMs) / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
}

export function formatShortCodeDisplay(shortCode: string): string {
  const cleaned = shortCode.replace(/[^A-Za-z0-9]/g, '').toUpperCase();
  if (cleaned.length <= 4) return cleaned;
  return `${cleaned.slice(0, 4)} - ${cleaned.slice(4, 8)}`;
}
