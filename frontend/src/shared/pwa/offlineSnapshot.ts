import { clearLastLocalNote } from './lastNote';

export const OFFLINE_SNAPSHOT_STORAGE_KEY = 'entre-nos-offline-snapshot';

/**
 * Snapshot mínimo e não sensível da Home para exibição offline somente leitura.
 * Proibido salvar e-mail, tokens, senhas, código curto, QR ou dados do usuário logado.
 */
export interface OfflineHomeSnapshot {
  savedAtUtc: string;
  state: 'unpaired' | 'active';
  scheduledForUtc: string | null;
  plannedTimeZoneIana: string | null;
  daysSinceLast: number | null;
  lastReunionAtUtc: string | null;
  reunionToday: boolean;
  isMeetingOverdue: boolean;
}

function isValidSnapshot(value: unknown): value is OfflineHomeSnapshot {
  if (typeof value !== 'object' || value === null) return false;
  const obj = value as Record<string, unknown>;
  if (typeof obj.savedAtUtc !== 'string') return false;
  if (obj.state !== 'unpaired' && obj.state !== 'active') return false;
  if (obj.scheduledForUtc !== null && typeof obj.scheduledForUtc !== 'string') {
    return false;
  }
  if (
    obj.plannedTimeZoneIana !== null &&
    typeof obj.plannedTimeZoneIana !== 'string'
  ) {
    return false;
  }
  if (obj.daysSinceLast !== null && typeof obj.daysSinceLast !== 'number') {
    return false;
  }
  if (obj.lastReunionAtUtc !== null && typeof obj.lastReunionAtUtc !== 'string') {
    return false;
  }
  if (typeof obj.reunionToday !== 'boolean') return false;
  if (typeof obj.isMeetingOverdue !== 'boolean') return false;
  return true;
}

export function saveOfflineSnapshot(snapshot: OfflineHomeSnapshot): void {
  const safeSnapshot: OfflineHomeSnapshot = {
    savedAtUtc: snapshot.savedAtUtc,
    state: snapshot.state,
    scheduledForUtc: snapshot.scheduledForUtc,
    plannedTimeZoneIana: snapshot.plannedTimeZoneIana,
    daysSinceLast: snapshot.daysSinceLast,
    lastReunionAtUtc: snapshot.lastReunionAtUtc,
    reunionToday: snapshot.reunionToday,
    isMeetingOverdue: snapshot.isMeetingOverdue,
  };

  try {
    window.localStorage.setItem(
      OFFLINE_SNAPSHOT_STORAGE_KEY,
      JSON.stringify(safeSnapshot),
    );
  } catch {
    // Storage indisponível — falha silenciosa segura.
  }
}

export function readOfflineSnapshot(): OfflineHomeSnapshot | null {
  try {
    const raw = window.localStorage.getItem(OFFLINE_SNAPSHOT_STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    return isValidSnapshot(parsed) ? parsed : null;
  } catch {
    return null;
  }
}

export function clearOfflineSnapshot(): void {
  try {
    window.localStorage.removeItem(OFFLINE_SNAPSHOT_STORAGE_KEY);
  } catch {
    // Storage indisponível.
  }
}

/**
 * Limpa snapshot offline e notifica o Service Worker para purgar caches de usuário.
 * Mantém explicitamente `entre-nos-theme` (preferência cosmética do aparelho).
 */
export async function purgeUserCaches(): Promise<void> {
  clearOfflineSnapshot();
  await clearLastLocalNote();

  if (typeof navigator === 'undefined' || !('serviceWorker' in navigator)) {
    return;
  }

  try {
    const message = { type: 'PURGE_USER_CACHE' };
    if (navigator.serviceWorker.controller) {
      navigator.serviceWorker.controller.postMessage(message);
    }
    const registration = await navigator.serviceWorker.getRegistration();
    registration?.active?.postMessage(message);
    registration?.waiting?.postMessage(message);
  } catch {
    // Ignora erros de comunicação com SW se não registrado.
  }
}
