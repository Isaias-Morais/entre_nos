import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { act, createElement } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { renderToStaticMarkup } from 'react-dom/server';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { LiveRegionProvider } from '@/shared/a11y';
import type {
  HomeResponse,
  ReunionSessionStartResponse,
  ReunionSessionStatusResponse,
} from '@/shared/api';
import {
  computeQrRemainingSeconds,
  formatSessionCountdown,
  formatShortCodeDisplay,
  getReunionPollInterval,
  QR_VISUAL_TTL_SECONDS,
  REUNION_POLL_INTERVAL_MS,
} from '@/features/reunion/polling';
import { QrPresenterCard } from '@/features/reunion/QrPresenterCard';
import { ReunionCelebrationCard } from '@/features/reunion/ReunionCelebrationCard';
import { ReunionPage } from '@/features/reunion/ReunionPage';
import { QrScannerSheet } from '@/features/reunion/QrScannerSheet';
import { ShortCodeInput } from '@/features/reunion/ShortCodeInput';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const reunionDir = path.resolve(__dirname, '../src/features/reunion');

const mockStart = vi.fn(async () => undefined);
const mockStop = vi.fn();
const mockDestroy = vi.fn();
let capturedConstructorArgs: unknown[] = [];

vi.mock('qr-scanner', () => {
  class MockQrScanner {
    constructor(...args: unknown[]) {
      capturedConstructorArgs = args;
    }
    start = mockStart;
    stop = mockStop;
    destroy = mockDestroy;
  }
  return { default: MockQrScanner };
});

const mockGetActiveHomeForReunion = vi.fn<() => Promise<HomeResponse>>();
const mockStartReunionSession = vi.fn<
  (idempotencyKey: string) => Promise<ReunionSessionStartResponse>
>();
const mockGetReunionSessionStatus = vi.fn<
  (sessionId: string) => Promise<ReunionSessionStatusResponse>
>();
const mockConfirmReunionSession = vi.fn();
const mockCancelReunionSession = vi.fn();

vi.mock('@/features/reunion/api', () => ({
  getActiveHomeForReunion: () => mockGetActiveHomeForReunion(),
  startReunionSession: (idempotencyKey: string) =>
    mockStartReunionSession(idempotencyKey),
  getReunionSessionStatus: (sessionId: string) =>
    mockGetReunionSessionStatus(sessionId),
  confirmReunionSession: (...args: unknown[]) =>
    mockConfirmReunionSession(...args),
  cancelReunionSession: (...args: unknown[]) =>
    mockCancelReunionSession(...args),
}));

declare global {
  var IS_REACT_ACT_ENVIRONMENT: boolean | undefined;
}

function createMemoryStorage(): Storage {
  const store = new Map<string, string>();
  return {
    get length() {
      return store.size;
    },
    clear: () => {
      store.clear();
    },
    getItem: (key: string) => store.get(key) ?? null,
    key: (index: number) => Array.from(store.keys())[index] ?? null,
    removeItem: (key: string) => {
      store.delete(key);
    },
    setItem: (key: string, value: string) => {
      store.set(key, String(value));
    },
  };
}

let container: HTMLDivElement | null = null;
let root: Root | null = null;

beforeEach(() => {
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  Object.defineProperty(window, 'localStorage', {
    configurable: true,
    writable: true,
    value: createMemoryStorage(),
  });
  Object.defineProperty(window, 'sessionStorage', {
    configurable: true,
    writable: true,
    value: createMemoryStorage(),
  });
  window.localStorage.clear();
  window.sessionStorage.clear();
  mockStart.mockClear();
  mockStart.mockResolvedValue(undefined);
  mockStop.mockClear();
  mockDestroy.mockClear();
  mockGetActiveHomeForReunion.mockReset();
  mockStartReunionSession.mockReset();
  mockGetReunionSessionStatus.mockReset();
  mockConfirmReunionSession.mockReset();
  mockCancelReunionSession.mockReset();
  capturedConstructorArgs = [];
  container = document.createElement('div');
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  vi.useRealTimers();
  if (root) {
    act(() => {
      root?.unmount();
    });
  }
  container?.remove();
  container = null;
  root = null;
});

describe('reunion polling helpers', () => {
  it('calcula intervalo normal, pausa em aba oculta/encerrada e aplica backoff', () => {
    expect(
      getReunionPollInterval({
        status: 'CHALLENGE_OPEN',
        isDocumentHidden: false,
        consecutiveErrors: 0,
      }),
    ).toBe(REUNION_POLL_INTERVAL_MS);

    expect(
      getReunionPollInterval({
        status: 'CHALLENGE_OPEN',
        isDocumentHidden: true,
        consecutiveErrors: 0,
      }),
    ).toBe(false);

    expect(
      getReunionPollInterval({
        status: 'BOTH_CONFIRMED',
        isDocumentHidden: false,
        consecutiveErrors: 0,
      }),
    ).toBe(false);

    expect(
      getReunionPollInterval({
        status: 'CHALLENGE_OPEN',
        isDocumentHidden: false,
        consecutiveErrors: 1,
      }),
    ).toBe(3000);

    expect(
      getReunionPollInterval({
        status: 'CHALLENGE_OPEN',
        isDocumentHidden: false,
        consecutiveErrors: 2,
      }),
    ).toBe(5000);

    expect(
      getReunionPollInterval({
        status: 'CHALLENGE_OPEN',
        isDocumentHidden: false,
        consecutiveErrors: 9,
      }),
    ).toBe(8000);
  });

  it('computeQrRemainingSeconds faz clamp 0..20 e nunca expõe os 5 s de grace', () => {
    const now = Date.parse('2026-12-25T12:00:00.000Z');
    expect(computeQrRemainingSeconds('2026-12-25T12:00:25.000Z', now)).toBe(
      QR_VISUAL_TTL_SECONDS,
    );
    expect(computeQrRemainingSeconds('2026-12-25T12:00:14.200Z', now)).toBe(15);
    expect(computeQrRemainingSeconds('2026-12-25T11:59:58.000Z', now)).toBe(0);
    expect(computeQrRemainingSeconds(null, now)).toBe(0);
    expect(computeQrRemainingSeconds('invalid', now)).toBe(0);
  });

  it('formatSessionCountdown e formatShortCodeDisplay formatam corretamente', () => {
    const now = Date.parse('2026-12-25T12:00:00.000Z');
    expect(formatSessionCountdown('2026-12-25T12:02:41.000Z', now)).toBe('02:41');
    expect(formatSessionCountdown('2026-12-25T11:59:00.000Z', now)).toBe('00:00');
    expect(formatShortCodeDisplay('a7k9-m4p2')).toBe('A7K9 - M4P2');
  });
});

describe('QrPresenterCard', () => {
  it('renderiza QR #000000/#FFFFFF em .qr-surface, <progress max="20"> sem style inline e código curto', () => {
    const html = renderToStaticMarkup(
      createElement(QrPresenterCard, {
        partnerDisplayName: 'Marina',
        qrPayload: 'entrenos-test-qr-token',
        remainingSeconds: 25,
        shortCode: 'A7K9M4P2',
        onCancel: () => undefined,
      }),
    );

    expect(html).toContain('qr-surface');
    expect(html).toContain('fill="#FFFFFF"');
    expect(html).toContain('fill="#000000"');
    expect(html).toContain('max="20"');
    expect(html).toContain('value="20"');
    expect(html).toContain('Novo QR em');
    expect(html).toContain('A7K9 - M4P2');
    expect(html).not.toMatch(/\sstyle="/i);
  });

  it('exibe aviso pós-F5 quando shortCode é null mantendo o QR ativo', () => {
    const html = renderToStaticMarkup(
      createElement(QrPresenterCard, {
        qrPayload: 'entrenos-test-qr-token',
        remainingSeconds: 12,
        shortCode: null,
        onCancel: () => undefined,
      }),
    );

    expect(html).toContain('fill="#000000"');
    expect(html).toContain('Por segurança, o código curto sumiu ao recarregar');
    expect(html).toContain('Cancelar solicitação');
    expect(html).not.toMatch(/\sstyle="/i);
  });
});

describe('ReunionCelebrationCard', () => {
  it('renderiza as 3 variações oficiais da regra de 48 h', () => {
    act(() => {
      root?.render(
        createElement(
          MemoryRouter,
          null,
          createElement(ReunionCelebrationCard, {
            confirmedAtUtc: '2026-12-25T15:00:00.000Z',
            originType: 'PLANNED',
            nextMeetingCleared: true,
            preservedNextMeetingAtUtc: null,
            timeZone: 'America/Sao_Paulo',
          }),
        ),
      );
    });
    expect(container?.textContent).toContain('Reencontro confirmado pelos dois!');
    expect(container?.textContent).toContain('Reencontro hoje!');
    expect(container?.textContent).toContain(
      'Vocês confirmaram juntos! Quando quiserem, é só marcar uma nova data.',
    );

    act(() => {
      root?.render(
        createElement(
          MemoryRouter,
          null,
          createElement(ReunionCelebrationCard, {
            confirmedAtUtc: '2026-12-25T15:00:00.000Z',
            originType: 'SURPRISE',
            nextMeetingCleared: false,
            preservedNextMeetingAtUtc: '2027-01-10T20:00:00.000Z',
            timeZone: 'America/Sao_Paulo',
          }),
        ),
      );
    });
    expect(container?.textContent).toContain(
      'Como o próximo encontro marcado está a mais de 48 horas, mantivemos essa data combinada.',
    );

    act(() => {
      root?.render(
        createElement(
          MemoryRouter,
          null,
          createElement(ReunionCelebrationCard, {
            confirmedAtUtc: '2026-12-25T15:00:00.000Z',
            originType: 'SURPRISE',
            nextMeetingCleared: false,
            preservedNextMeetingAtUtc: null,
            timeZone: 'America/Sao_Paulo',
          }),
        ),
      );
    });
    expect(container?.textContent).toContain(
      'Que bom! Esse reencontro surpresa já está salvo no histórico de vocês.',
    );
  });
});

describe('ShortCodeInput', () => {
  it('mantém atributos de segurança, formata XXXX-XXXX e nunca escreve em storage', () => {
    const onChange = vi.fn();
    act(() => {
      root?.render(
        createElement(ShortCodeInput, {
          value: 'a7k9m4p2',
          onChange,
          attemptsRemaining: 4,
        }),
      );
    });

    const input = container?.querySelector('input');
    expect(input).not.toBeNull();
    expect(input?.value).toBe('A7K9-M4P2');
    expect(input?.getAttribute('autocomplete')).toBe('off');
    expect(input?.getAttribute('autocorrect')).toBe('off');
    expect(input?.getAttribute('autocapitalize')).toBe('characters');
    expect(input?.getAttribute('spellcheck')).toBe('false');
    expect(input?.className).toContain('font-mono');
    expect(container?.textContent).toContain('Tentativas restantes: 4 de 5');
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it('desabilita input e exibe mensagem de bloqueio com 0 tentativas', () => {
    act(() => {
      root?.render(
        createElement(ShortCodeInput, {
          value: '',
          onChange: vi.fn(),
          attemptsRemaining: 0,
        }),
      );
    });

    const input = container?.querySelector('input');
    expect(input?.disabled).toBe(true);
    expect(container?.textContent).toContain(
      'Muitas tentativas seguidas. Por segurança, esta confirmação foi encerrada.',
    );
  });
});

describe('QrScannerSheet', () => {
  it('inicia na explicação just-in-time sem carregar qr-scanner até o clique', async () => {
    act(() => {
      root?.render(
        createElement(QrScannerSheet, {
          open: true,
          onClose: vi.fn(),
          onSwitchToShortCode: vi.fn(),
          onDecoded: vi.fn(),
        }),
      );
    });

    expect(container?.textContent).toContain(
      'Usamos a câmera só agora para ler o QR. Nada é salvo ou enviado.',
    );
    expect(mockStart).not.toHaveBeenCalled();

    const allowButton = Array.from(container?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.includes('Permitir câmera'),
    );
    expect(allowButton).toBeDefined();

    await act(async () => {
      allowButton?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
      await Promise.resolve();
    });

    const video = container?.querySelector('video');
    expect(video).not.toBeNull();
    expect(
      Boolean(video?.hasAttribute('playsinline') || video?.playsInline),
    ).toBe(true);
    expect(Boolean(video?.hasAttribute('muted') || video?.muted)).toBe(true);
    expect(Boolean(video?.hasAttribute('autoplay') || video?.autoplay)).toBe(
      true,
    );
    expect(mockStart).toHaveBeenCalledTimes(1);
    expect(capturedConstructorArgs[0]).toBe(video);
    const options = capturedConstructorArgs[2] as Record<string, unknown> | undefined;
    expect(options?.highlightScanRegion).toBeUndefined();
    expect(options?.highlightCodeOutline).toBeUndefined();

    act(() => {
      root?.render(
        createElement(QrScannerSheet, {
          open: false,
          onClose: vi.fn(),
          onSwitchToShortCode: vi.fn(),
          onDecoded: vi.fn(),
        }),
      );
    });

    expect(mockDestroy).toHaveBeenCalled();
  });

  it('mostra fallback de código curto quando a câmera falha ou é negada', async () => {
    mockStart.mockRejectedValueOnce(new Error('Permission denied'));
    const onSwitchToShortCode = vi.fn();

    act(() => {
      root?.render(
        createElement(QrScannerSheet, {
          open: true,
          onClose: vi.fn(),
          onSwitchToShortCode,
          onDecoded: vi.fn(),
        }),
      );
    });

    const allowButton = Array.from(container?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.includes('Permitir câmera'),
    );

    await act(async () => {
      allowButton?.click();
      await new Promise((resolve) => setTimeout(resolve, 0));
      await Promise.resolve();
    });

    expect(container?.textContent).toContain(
      'Sem acesso à câmera. Você pode confirmar digitando o código curto.',
    );

    const codeButton = Array.from(container?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.includes('Digitar código curto'),
    );
    act(() => {
      codeButton?.click();
    });
    expect(onSwitchToShortCode).toHaveBeenCalledTimes(1);
  });

  it('exibe aviso de QR rotacionado quando rotatedNotice é true', () => {
    act(() => {
      root?.render(
        createElement(QrScannerSheet, {
          open: true,
          onClose: vi.fn(),
          onSwitchToShortCode: vi.fn(),
          onDecoded: vi.fn(),
          rotatedNotice: true,
        }),
      );
    });

    expect(container?.textContent).toContain(
      'O QR acabou de atualizar. Escaneie novamente ou use o código curto.',
    );
  });
});

describe('reunion static security guardrails', () => {
  it('garante import lazy de qr-scanner, zero storage, zero style inline e zero API insegura', () => {
    const files = [
      'QrScannerSheet.tsx',
      'ShortCodeInput.tsx',
      'ReunionPage.tsx',
      'QrPresenterCard.tsx',
      'ReunionCelebrationCard.tsx',
    ];

    for (const file of files) {
      const source = readFileSync(path.join(reunionDir, file), 'utf-8');
      expect(source).not.toMatch(/style=\{\{/);
      expect(source).not.toMatch(/dangerouslySetInnerHTML/);
      expect(source).not.toMatch(/\beval\s*\(|new\s+Function/);
      expect(source).not.toMatch(/localStorage|sessionStorage/);
      expect(source).not.toMatch(/geolocation/i);
    }

    const scannerSource = readFileSync(
      path.join(reunionDir, 'QrScannerSheet.tsx'),
      'utf-8',
    );
    expect(scannerSource).toMatch(/await import\('qr-scanner'\)/);
    expect(scannerSource).not.toMatch(/^import\s+(?!type\b).*from\s+'qr-scanner'/m);
  });
});

describe('ReunionPage QR poll regression', () => {
  function renderReunionPage() {
    const queryClient = new QueryClient({
      defaultOptions: {
        queries: { retry: false },
      },
    });
    act(() => {
      root?.render(
        createElement(
          QueryClientProvider,
          { client: queryClient },
          createElement(
            LiveRegionProvider,
            null,
            createElement(
              MemoryRouter,
              { initialEntries: ['/reencontro'] },
              createElement(ReunionPage),
            ),
          ),
        ),
      );
    });
  }

  function makeActiveHome(
    serverNowIso: string,
    plannedMeeting: HomeResponse['planned_meeting'] = null,
  ): HomeResponse {
    return {
      server_now_utc: serverNowIso,
      state: 'active',
      pair: {
        id: 'pair-1',
        status: 'ACTIVE',
        created_at_utc: '2026-12-01T12:00:00.000Z',
        ended_at_utc: null,
      },
      partner: {
        display_name: 'Marina',
        timezone_iana: 'America/Sao_Paulo',
        is_anonymized: false,
      },
      planned_meeting: plannedMeeting,
      last_reunion_at_utc: null,
      days_since_last: null,
      reunion_today: false,
      is_meeting_overdue: false,
      open_reunion_session: null,
    };
  }

  it('mantém o SVG do QR visível quando poll intermediário retorna qr_payload null e atualiza na rotação', async () => {
    vi.useFakeTimers();
    const baseMs = Date.parse('2026-12-25T15:00:00.000Z');
    vi.setSystemTime(baseMs);

    const sessionExpiresAt = new Date(baseMs + 180_000).toISOString();
    const initialQrExpiresAt = new Date(baseMs + 20_000).toISOString();
    const rotatedQrExpiresAt = new Date(baseMs + 25_000).toISOString();

    mockGetActiveHomeForReunion.mockResolvedValue(
      makeActiveHome(new Date(baseMs).toISOString()),
    );
    mockStartReunionSession.mockResolvedValue({
      session_id: 'sess-1',
      pair_id: 'pair-1',
      status: 'CHALLENGE_OPEN',
      role: 'initiator',
      expires_at_utc: sessionExpiresAt,
      qr_payload: 'qr-inicial-v1',
      qr_visual_expires_at_utc: initialQrExpiresAt,
      short_code: 'A7K9M4P2',
      attempts_remaining: 5,
      server_now_utc: new Date(baseMs).toISOString(),
      already_open: false,
    });
    mockGetReunionSessionStatus
      .mockResolvedValueOnce({
        session_id: 'sess-1',
        pair_id: 'pair-1',
        status: 'CHALLENGE_OPEN',
        close_reason: null,
        role: 'initiator',
        expires_at_utc: sessionExpiresAt,
        closed_at_utc: null,
        qr_payload: null,
        qr_visual_expires_at_utc: initialQrExpiresAt,
        attempts_remaining: 5,
        server_now_utc: new Date(baseMs + REUNION_POLL_INTERVAL_MS).toISOString(),
      })
      .mockResolvedValueOnce({
        session_id: 'sess-1',
        pair_id: 'pair-1',
        status: 'CHALLENGE_OPEN',
        close_reason: null,
        role: 'initiator',
        expires_at_utc: sessionExpiresAt,
        closed_at_utc: null,
        qr_payload: 'qr-rotacionado-v2',
        qr_visual_expires_at_utc: rotatedQrExpiresAt,
        attempts_remaining: 5,
        server_now_utc: new Date(
          baseMs + REUNION_POLL_INTERVAL_MS * 2,
        ).toISOString(),
      });

    renderReunionPage();
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    const startButton = Array.from(container?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.includes('Iniciar confirmação (mostrar QR)'),
    );
    expect(startButton).toBeDefined();

    await act(async () => {
      startButton?.click();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(mockStartReunionSession).toHaveBeenCalledTimes(1);
    const initialPath = container
      ?.querySelector('svg[role="img"] path')
      ?.getAttribute('d');
    expect(initialPath).toBeTruthy();
    expect(container?.textContent).not.toContain('Gerando novo QR…');

    // Poll intermediário (2,5 s) retorna qr_payload: null — QR deve permanecer visível.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(REUNION_POLL_INTERVAL_MS);
    });

    expect(mockGetReunionSessionStatus).toHaveBeenCalledTimes(1);
    const pathAfterNullPoll = container
      ?.querySelector('svg[role="img"] path')
      ?.getAttribute('d');
    expect(pathAfterNullPoll).toBe(initialPath);
    expect(container?.textContent).not.toContain('Gerando novo QR…');

    // Poll seguinte traz QR rotacionado — SVG deve atualizar com novo path.
    await act(async () => {
      await vi.advanceTimersByTimeAsync(REUNION_POLL_INTERVAL_MS);
    });

    expect(mockGetReunionSessionStatus).toHaveBeenCalledTimes(2);
    const rotatedPath = container
      ?.querySelector('svg[role="img"] path')
      ?.getAttribute('d');
    expect(rotatedPath).toBeTruthy();
    expect(rotatedPath).not.toBe(initialPath);
  });

  it('usa mensagem da regra de 48 h (SURPRISE) para o iniciador quando há encontro preservado', async () => {
    vi.useFakeTimers();
    const baseMs = Date.parse('2026-12-25T15:00:00.000Z');
    vi.setSystemTime(baseMs);

    const sessionExpiresAt = new Date(baseMs + 180_000).toISOString();
    const qrExpiresAt = new Date(baseMs + 20_000).toISOString();
    const preservedMeetingUtc = '2027-01-10T20:00:00.000Z';

    mockGetActiveHomeForReunion
      .mockResolvedValueOnce(makeActiveHome(new Date(baseMs).toISOString()))
      .mockResolvedValueOnce(
        makeActiveHome(new Date(baseMs + REUNION_POLL_INTERVAL_MS).toISOString(), {
          pair_id: 'pair-1',
          scheduled_for_utc: preservedMeetingUtc,
          timezone_iana: 'America/Sao_Paulo',
          version: 1,
          updated_by_self: true,
          updated_by_label: 'Você',
          updated_at_utc: '2026-12-20T12:00:00.000Z',
          server_now_utc: new Date(
            baseMs + REUNION_POLL_INTERVAL_MS,
          ).toISOString(),
        }),
      );
    mockStartReunionSession.mockResolvedValue({
      session_id: 'sess-2',
      pair_id: 'pair-1',
      status: 'CHALLENGE_OPEN',
      role: 'initiator',
      expires_at_utc: sessionExpiresAt,
      qr_payload: 'qr-inicial-v1',
      qr_visual_expires_at_utc: qrExpiresAt,
      short_code: 'A7K9M4P2',
      attempts_remaining: 5,
      server_now_utc: new Date(baseMs).toISOString(),
      already_open: false,
    });
    mockGetReunionSessionStatus.mockResolvedValueOnce({
      session_id: 'sess-2',
      pair_id: 'pair-1',
      status: 'BOTH_CONFIRMED',
      close_reason: 'BOTH_CONFIRMED',
      role: 'initiator',
      expires_at_utc: sessionExpiresAt,
      closed_at_utc: new Date(baseMs + REUNION_POLL_INTERVAL_MS).toISOString(),
      qr_payload: null,
      qr_visual_expires_at_utc: null,
      attempts_remaining: 5,
      server_now_utc: new Date(baseMs + REUNION_POLL_INTERVAL_MS).toISOString(),
    });

    renderReunionPage();
    await act(async () => {
      await Promise.resolve();
      await Promise.resolve();
    });

    const startButton = Array.from(container?.querySelectorAll('button') ?? []).find(
      (btn) => btn.textContent?.includes('Iniciar confirmação (mostrar QR)'),
    );
    await act(async () => {
      startButton?.click();
      await Promise.resolve();
      await Promise.resolve();
    });

    await act(async () => {
      await vi.advanceTimersByTimeAsync(REUNION_POLL_INTERVAL_MS);
    });

    expect(container?.textContent).toContain(
      'Como o próximo encontro marcado está a mais de 48 horas, mantivemos essa data combinada.',
    );
  });
});
