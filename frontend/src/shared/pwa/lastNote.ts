export const LAST_NOTE_CACHE_NAME = 'entre-nos-last-note';
export const LAST_NOTE_REQUEST_PATH = '/__local/last-note';

export interface LocalAffectionNote {
  from: string;
  text: string;
  sent_at_utc: string;
}

function isValidLocalNote(value: unknown): value is LocalAffectionNote {
  if (typeof value !== 'object' || value === null) return false;
  const obj = value as Record<string, unknown>;
  return (
    typeof obj.from === 'string' &&
    obj.from.trim().length > 0 &&
    typeof obj.text === 'string' &&
    obj.text.trim().length > 0 &&
    typeof obj.sent_at_utc === 'string' &&
    obj.sent_at_utc.trim().length > 0
  );
}

/**
 * Lê o último carinho recebido salvo localmente pelo `sw-push.js` (zero Supabase).
 */
export async function readLastLocalNote(): Promise<LocalAffectionNote | null> {
  if (typeof caches === 'undefined') return null;
  try {
    const cache = await caches.open(LAST_NOTE_CACHE_NAME);
    const response = await cache.match(LAST_NOTE_REQUEST_PATH);
    if (!response) return null;
    const data: unknown = await response.json();
    if (!isValidLocalNote(data)) return null;
    return {
      from: data.from.slice(0, 30),
      text: data.text.slice(0, 140),
      sent_at_utc: data.sent_at_utc,
    };
  } catch {
    return null;
  }
}

/**
 * Remove o último carinho salvo localmente no aparelho.
 */
export async function clearLastLocalNote(): Promise<void> {
  if (typeof caches === 'undefined') return;
  try {
    await caches.delete(LAST_NOTE_CACHE_NAME);
  } catch {
    // Storage indisponível — falha silenciosa segura.
  }
}
