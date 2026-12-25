import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  apiClient,
  ApiError,
  clearAuthMemory,
  COLD_START_THRESHOLD_MS,
  createIdempotencyKey,
  getCsrfToken,
  setCsrfToken,
  subscribeColdStart,
} from '@/shared/api';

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

function jsonResponse(
  body: unknown,
  init: ResponseInit = {},
): Response {
  const headers = new Headers(init.headers);
  if (!headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  return new Response(JSON.stringify(body), {
    status: init.status ?? 200,
    headers,
  });
}

describe('apiClient', () => {
  beforeEach(() => {
    clearAuthMemory();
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
    Object.defineProperty(navigator, 'onLine', {
      configurable: true,
      value: true,
    });
  });

  afterEach(() => {
    clearAuthMemory();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('mantém CSRF token apenas em memória e injeta apenas em mutações', async () => {
    setCsrfToken('csrf-memory-secret-123');
    expect(getCsrfToken()).toBe('csrf-memory-secret-123');
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);

    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockImplementation(async () => jsonResponse({ ok: true }));

    await apiClient.get('/api/v1/home');
    const getHeaders = new Headers(fetchMock.mock.calls[0]?.[1]?.headers);
    expect(getHeaders.get('X-CSRF-Token')).toBeNull();
    expect(fetchMock.mock.calls[0]?.[1]?.credentials).toBe('same-origin');

    const key = createIdempotencyKey();
    await apiClient.post(
      '/api/v1/invites',
      {},
      { idempotencyKey: key },
    );
    const postHeaders = new Headers(fetchMock.mock.calls[1]?.[1]?.headers);
    expect(postHeaders.get('X-CSRF-Token')).toBe('csrf-memory-secret-123');
    expect(postHeaders.get('Idempotency-Key')).toBe(key);
  });

  it('interpreta envelope canônico ApiError com code, request_id e Retry-After', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      jsonResponse(
        {
          error: {
            code: 'RATE_LIMITED',
            message: 'Too many requests',
            request_id: 'req-abc-123',
          },
        },
        { status: 429, headers: { 'Retry-After': '15' } },
      ),
    );

    let caught: unknown;
    try {
      await apiClient.get('/api/v1/home');
    } catch (err) {
      caught = err;
    }

    expect(caught).toBeInstanceOf(ApiError);
    const apiErr = caught as ApiError;
    expect(apiErr.status).toBe(429);
    expect(apiErr.code).toBe('RATE_LIMITED');
    expect(apiErr.requestId).toBe('req-abc-123');
    expect(apiErr.retryAfterSeconds).toBe(15);
    expect(apiErr.message).toContain('Muitas tentativas');
  });

  it('bloqueia imediatamente com ApiError offline quando navigator.onLine é false', async () => {
    Object.defineProperty(navigator, 'onLine', {
      configurable: true,
      value: false,
    });
    const fetchSpy = vi.spyOn(globalThis, 'fetch');

    await expect(apiClient.get('/api/v1/home')).rejects.toMatchObject({
      code: 'NETWORK_OFFLINE',
      isOffline: true,
    });
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('retorna undefined em respostas 204 No Content', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(null, { status: 204 }),
    );
    const result = await apiClient.post('/api/v1/auth/logout');
    expect(result).toBeUndefined();
  });

  it('notifica listeners de cold start após COLD_START_THRESHOLD_MS', async () => {
    vi.useFakeTimers();

    const states: boolean[] = [];
    const unsubscribe = subscribeColdStart((active) => states.push(active));

    let resolveFetch!: (res: Response) => void;
    vi.spyOn(globalThis, 'fetch').mockImplementationOnce(
      () =>
        new Promise<Response>((resolve) => {
          resolveFetch = resolve;
        }),
    );

    const pending = apiClient.get('/api/v1/home');
    await vi.advanceTimersByTimeAsync(COLD_START_THRESHOLD_MS + 50);
    expect(states).toContain(true);

    resolveFetch(jsonResponse({ ok: true }));
    await pending;
    expect(states[states.length - 1]).toBe(false);

    unsubscribe();
  });
});
