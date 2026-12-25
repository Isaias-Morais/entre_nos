import { act, createElement } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  computeCountdown,
  computeDaysSince,
  formatUtcDateTime,
  isValidTimeZone,
  useServerClock,
  type UseServerClockResult,
} from '@/shared/clock';

(globalThis as Record<string, unknown>).IS_REACT_ACT_ENVIRONMENT = true;

describe('serverClock', () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement('div');
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => {
      root.unmount();
    });
    container.remove();
    vi.restoreAllMocks();
  });

  it('calcula countdown futuro e passado corretamente', () => {
    const now = Date.parse('2026-12-01T12:00:00Z');
    const future = Date.parse('2026-12-03T15:04:05Z');
    const parts = computeCountdown(future, now);
    expect(parts.isPast).toBe(false);
    expect(parts.days).toBe(2);
    expect(parts.hours).toBe(3);
    expect(parts.minutes).toBe(4);
    expect(parts.seconds).toBe(5);

    const pastParts = computeCountdown(now - 60_000, now);
    expect(pastParts.isPast).toBe(true);
    expect(pastParts.totalSeconds).toBe(0);
  });

  it('calcula daysSince com piso zero para datas futuras', () => {
    const now = Date.parse('2026-12-10T12:00:00Z');
    expect(computeDaysSince(Date.parse('2026-12-05T10:00:00Z'), now)).toBe(5);
    expect(computeDaysSince(Date.parse('2026-12-10T01:00:00Z'), now)).toBe(0);
    expect(computeDaysSince(Date.parse('2026-12-12T00:00:00Z'), now)).toBe(0);
  });

  it('valida fusos IANA e formata datas com Intl.DateTimeFormat', () => {
    expect(isValidTimeZone('America/Sao_Paulo')).toBe(true);
    expect(isValidTimeZone('Europe/Lisbon')).toBe(true);
    expect(isValidTimeZone('Mars/Olympus')).toBe(false);
    expect(isValidTimeZone('')).toBe(false);

    const sp = formatUtcDateTime('2026-12-25T23:00:00Z', {
      timeZone: 'America/Sao_Paulo',
    });
    const lisbon = formatUtcDateTime('2026-12-25T23:00:00Z', {
      timeZone: 'Europe/Lisbon',
    });
    expect(sp).toContain('20:00');
    expect(lisbon).toContain('23:00');
  });

  it('ancora useServerClock em (server_now_utc, performance.now()) sem ler Date.now()', () => {
    const dateNowSpy = vi.spyOn(Date, 'now').mockImplementation(() => {
      throw new Error('Date.now não deve ser usado pelo relógio do servidor!');
    });

    let monotonicValue = 1_000;
    vi.spyOn(performance, 'now').mockImplementation(() => monotonicValue);

    let captured: UseServerClockResult | null = null;
    function Probe() {
      captured = useServerClock('2026-12-01T12:00:00.000Z', 0);
      return null;
    }

    act(() => {
      root.render(createElement(Probe));
    });

    expect(captured).not.toBeNull();
    expect(captured!.hasSynced).toBe(true);
    expect(captured!.getServerNowMs()).toBe(Date.parse('2026-12-01T12:00:00.000Z'));

    monotonicValue = 1_000 + 90_000; // +90 s
    expect(captured!.getServerNowMs()).toBe(
      Date.parse('2026-12-01T12:01:30.000Z'),
    );
    const countdown = captured!.getCountdown('2026-12-01T12:03:00.000Z');
    expect(countdown?.totalSeconds).toBe(90);
    expect(countdown?.minutes).toBe(1);
    expect(countdown?.seconds).toBe(30);

    expect(dateNowSpy).not.toHaveBeenCalled();
  });
});
