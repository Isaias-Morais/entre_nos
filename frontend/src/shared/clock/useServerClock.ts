import { useCallback, useEffect, useRef, useState } from 'react';

export interface ServerClockAnchor {
  serverMs: number;
  monotonicMs: number;
}

export interface CountdownParts {
  totalSeconds: number;
  days: number;
  hours: number;
  minutes: number;
  seconds: number;
  isPast: boolean;
}

export interface UseServerClockResult {
  anchor: ServerClockAnchor | null;
  hasSynced: boolean;
  syncServerTime: (serverNowUtc: string) => void;
  getServerNowMs: () => number | null;
  getCountdown: (targetUtc: string | null | undefined) => CountdownParts | null;
  getDaysSince: (pastUtc: string | null | undefined) => number | null;
  formatDateTime: (
    isoUtc: string | null | undefined,
    options?: FormatDateTimeOptions,
  ) => string;
  formatShortDate: (
    isoUtc: string | null | undefined,
    timeZone?: string | null,
  ) => string;
  formatTimeOnly: (
    isoUtc: string | null | undefined,
    timeZone?: string | null,
  ) => string;
  getLocalTimeZone: () => string;
  isDifferentTimeZone: (otherTimeZone: string | null | undefined) => boolean;
}

export interface FormatDateTimeOptions {
  timeZone?: string | null;
  includeTimeZoneName?: boolean;
  month?: 'short' | 'long' | '2-digit';
}

function parseUtcMs(isoUtc: string | null | undefined): number | null {
  if (!isoUtc) return null;
  const parsed = Date.parse(isoUtc);
  return Number.isFinite(parsed) ? parsed : null;
}

function resolveMonotonicNow(): number {
  if (typeof performance !== 'undefined' && typeof performance.now === 'function') {
    return performance.now();
  }
  return 0;
}

export function getLocalTimeZone(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC';
  } catch {
    return 'UTC';
  }
}

export function isValidTimeZone(timeZone: string | null | undefined): timeZone is string {
  if (!timeZone || typeof timeZone !== 'string') return false;
  try {
    Intl.DateTimeFormat('pt-BR', { timeZone });
    return true;
  } catch {
    return false;
  }
}

export function computeCountdown(
  targetMs: number,
  nowMs: number,
): CountdownParts {
  const diffMs = targetMs - nowMs;
  const isPast = diffMs <= 0;
  const absSeconds = Math.max(0, Math.floor(Math.abs(diffMs) / 1000));
  const days = Math.floor(absSeconds / 86_400);
  const hours = Math.floor((absSeconds % 86_400) / 3_600);
  const minutes = Math.floor((absSeconds % 3_600) / 60);
  const seconds = absSeconds % 60;

  return {
    totalSeconds: isPast ? 0 : absSeconds,
    days,
    hours,
    minutes,
    seconds,
    isPast,
  };
}

export function computeDaysSince(pastMs: number, nowMs: number): number {
  const diffMs = nowMs - pastMs;
  if (diffMs <= 0) return 0;
  return Math.floor(diffMs / 86_400_000);
}

export function formatUtcDateTime(
  isoUtc: string | null | undefined,
  options: FormatDateTimeOptions = {},
): string {
  const ms = parseUtcMs(isoUtc);
  if (ms === null) return '';

  const timeZone = isValidTimeZone(options.timeZone)
    ? options.timeZone
    : undefined;

  try {
    return new Intl.DateTimeFormat('pt-BR', {
      day: '2-digit',
      month: options.month ?? 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      timeZone,
      ...(options.includeTimeZoneName ? { timeZoneName: 'short' } : {}),
    }).format(new Date(ms));
  } catch {
    return '';
  }
}

export function formatUtcShortDate(
  isoUtc: string | null | undefined,
  timeZone?: string | null,
): string {
  const ms = parseUtcMs(isoUtc);
  if (ms === null) return '';
  const validTz = isValidTimeZone(timeZone) ? timeZone : undefined;

  try {
    return new Intl.DateTimeFormat('pt-BR', {
      day: '2-digit',
      month: 'short',
      year: 'numeric',
      timeZone: validTz,
    }).format(new Date(ms));
  } catch {
    return '';
  }
}

export function formatUtcTimeOnly(
  isoUtc: string | null | undefined,
  timeZone?: string | null,
): string {
  const ms = parseUtcMs(isoUtc);
  if (ms === null) return '';
  const validTz = isValidTimeZone(timeZone) ? timeZone : undefined;

  try {
    return new Intl.DateTimeFormat('pt-BR', {
      hour: '2-digit',
      minute: '2-digit',
      timeZone: validTz,
    }).format(new Date(ms));
  } catch {
    return '';
  }
}

/**
 * Relógio ancorado no servidor: usa `(server_now_utc, performance.now())`
 * e nunca lê `Date.now()` para cálculos de prazo ou contagem.
 */
export function useServerClock(
  initialServerNowUtc?: string | null,
  tickIntervalMs = 0,
): UseServerClockResult {
  const anchorRef = useRef<ServerClockAnchor | null>(null);
  const [anchor, setAnchor] = useState<ServerClockAnchor | null>(() => {
    const serverMs = parseUtcMs(initialServerNowUtc);
    if (serverMs === null) return null;
    const initial = { serverMs, monotonicMs: resolveMonotonicNow() };
    anchorRef.current = initial;
    return initial;
  });
  const [, setTick] = useState(0);

  const syncServerTime = useCallback((serverNowUtc: string) => {
    const serverMs = parseUtcMs(serverNowUtc);
    if (serverMs === null) return;
    const nextAnchor: ServerClockAnchor = {
      serverMs,
      monotonicMs: resolveMonotonicNow(),
    };
    anchorRef.current = nextAnchor;
    setAnchor(nextAnchor);
  }, []);

  useEffect(() => {
    if (initialServerNowUtc) {
      syncServerTime(initialServerNowUtc);
    }
  }, [initialServerNowUtc, syncServerTime]);

  useEffect(() => {
    if (tickIntervalMs <= 0 || !anchor) return;
    const intervalId = window.setInterval(() => {
      setTick((value) => (value + 1) % 1_000_000);
    }, tickIntervalMs);
    return () => {
      window.clearInterval(intervalId);
    };
  }, [anchor, tickIntervalMs]);

  const getServerNowMs = useCallback((): number | null => {
    const current = anchorRef.current;
    if (!current) return null;
    const elapsed = Math.max(0, resolveMonotonicNow() - current.monotonicMs);
    return current.serverMs + elapsed;
  }, []);

  const getCountdown = useCallback(
    (targetUtc: string | null | undefined): CountdownParts | null => {
      const targetMs = parseUtcMs(targetUtc);
      const nowMs = getServerNowMs();
      if (targetMs === null || nowMs === null) return null;
      return computeCountdown(targetMs, nowMs);
    },
    [getServerNowMs],
  );

  const getDaysSince = useCallback(
    (pastUtc: string | null | undefined): number | null => {
      const pastMs = parseUtcMs(pastUtc);
      const nowMs = getServerNowMs();
      if (pastMs === null || nowMs === null) return null;
      return computeDaysSince(pastMs, nowMs);
    },
    [getServerNowMs],
  );

  const isDifferentTimeZone = useCallback(
    (otherTimeZone: string | null | undefined): boolean => {
      if (!isValidTimeZone(otherTimeZone)) return false;
      const localTz = getLocalTimeZone();
      return otherTimeZone !== localTz;
    },
    [],
  );

  return {
    anchor,
    hasSynced: anchor !== null,
    syncServerTime,
    getServerNowMs,
    getCountdown,
    getDaysSince,
    formatDateTime: formatUtcDateTime,
    formatShortDate: formatUtcShortDate,
    formatTimeOnly: formatUtcTimeOnly,
    getLocalTimeZone,
    isDifferentTimeZone,
  };
}
