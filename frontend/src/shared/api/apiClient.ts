import {
  getMessageForErrorCode,
  NETWORK_ERROR_MESSAGE,
  OFFLINE_ERROR_MESSAGE,
  TIMEOUT_ERROR_MESSAGE,
} from './errorMessages';
import type { ApiErrorEnvelope, ErrorCode } from './types';

export const REQUEST_TIMEOUT_MS = 45_000;
export const COLD_START_THRESHOLD_MS = 3_000;

const MUTATION_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);

/* Token CSRF mantido exclusivamente em memória (nunca em localStorage/sessionStorage). */
let inMemoryCsrfToken: string | null = null;

export function getCsrfToken(): string | null {
  return inMemoryCsrfToken;
}

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token && token.trim().length > 0 ? token.trim() : null;
}

export function clearAuthMemory(): void {
  inMemoryCsrfToken = null;
}

export function createIdempotencyKey(): string {
  if (
    typeof crypto !== 'undefined' &&
    typeof crypto.randomUUID === 'function'
  ) {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (typeof crypto !== 'undefined' && typeof crypto.getRandomValues === 'function') {
    crypto.getRandomValues(bytes);
  } else {
    throw new Error('Ambiente sem gerador criptográfico seguro para Idempotency-Key.');
  }
  bytes[6] = ((bytes[6] ?? 0) & 0x0f) | 0x40;
  bytes[8] = ((bytes[8] ?? 0) & 0x3f) | 0x80;
  const hex = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

/* ---------------- Cold start tracker ---------------- */

type ColdStartListener = (isColdStart: boolean) => void;

const coldStartListeners = new Set<ColdStartListener>();
const activeSlowRequests = new Set<number>();
let nextRequestSeq = 1;

function notifyColdStart(): void {
  const active = activeSlowRequests.size > 0;
  coldStartListeners.forEach((listener) => listener(active));
}

export function subscribeColdStart(listener: ColdStartListener): () => void {
  coldStartListeners.add(listener);
  listener(activeSlowRequests.size > 0);
  return () => {
    coldStartListeners.delete(listener);
  };
}

export function isColdStartActive(): boolean {
  return activeSlowRequests.size > 0;
}

/* ---------------- ApiError ---------------- */

export interface ApiErrorOptions {
  status: number;
  code: ErrorCode | string;
  message: string;
  requestId?: string | null;
  details?: unknown;
  retryAfterSeconds?: number | null;
  isNetworkError?: boolean;
  isTimeout?: boolean;
  isOffline?: boolean;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: ErrorCode | string;
  readonly requestId: string | null;
  readonly details: unknown;
  readonly retryAfterSeconds: number | null;
  readonly isNetworkError: boolean;
  readonly isTimeout: boolean;
  readonly isOffline: boolean;

  constructor(options: ApiErrorOptions) {
    super(options.message);
    this.name = 'ApiError';
    this.status = options.status;
    this.code = options.code;
    this.requestId = options.requestId ?? null;
    this.details = options.details ?? null;
    this.retryAfterSeconds = options.retryAfterSeconds ?? null;
    this.isNetworkError = options.isNetworkError ?? false;
    this.isTimeout = options.isTimeout ?? false;
    this.isOffline = options.isOffline ?? false;
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function getApiErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    return error.message;
  }
  return getMessageForErrorCode('INTERNAL_ERROR');
}

function parseRetryAfter(headerValue: string | null): number | null {
  if (!headerValue) return null;
  const seconds = Number(headerValue.trim());
  if (Number.isFinite(seconds) && seconds >= 0) {
    return seconds;
  }
  return null;
}

function isErrorEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (typeof value !== 'object' || value === null) return false;
  const obj = value as Record<string, unknown>;
  if (typeof obj.error !== 'object' || obj.error === null) return false;
  const inner = obj.error as Record<string, unknown>;
  return typeof inner.code === 'string';
}

/* ---------------- Core Request ---------------- */

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  idempotencyKey?: string;
  skipCsrf?: boolean;
  signal?: AbortSignal;
  timeoutMs?: number;
  headers?: Record<string, string>;
}

async function parseErrorResponse(response: Response): Promise<ApiError> {
  const retryAfterSeconds = parseRetryAfter(response.headers.get('Retry-After'));
  const headerRequestId = response.headers.get('X-Request-ID');

  let parsedBody: unknown = null;
  const contentType = response.headers.get('Content-Type') ?? '';
  if (contentType.includes('application/json')) {
    try {
      parsedBody = await response.json();
    } catch {
      parsedBody = null;
    }
  }

  if (isErrorEnvelope(parsedBody)) {
    const { code, message, request_id, details } = parsedBody.error;
    return new ApiError({
      status: response.status,
      code,
      message: getMessageForErrorCode(code, message),
      requestId: request_id || headerRequestId,
      details,
      retryAfterSeconds,
    });
  }

  const fallbackCode: ErrorCode =
    response.status === 401
      ? 'UNAUTHENTICATED'
      : response.status === 403
        ? 'FORBIDDEN'
        : response.status === 404
          ? 'NOT_FOUND'
          : response.status === 429
            ? 'RATE_LIMITED'
            : response.status === 503
              ? 'SERVER_BUSY'
              : 'INTERNAL_ERROR';

  return new ApiError({
    status: response.status,
    code: fallbackCode,
    message: getMessageForErrorCode(fallbackCode),
    requestId: headerRequestId,
    retryAfterSeconds,
  });
}

async function executeFetch(
  path: string,
  options: RequestOptions = {},
): Promise<Response> {
  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    throw new ApiError({
      status: 0,
      code: 'NETWORK_OFFLINE',
      message: OFFLINE_ERROR_MESSAGE,
      isOffline: true,
      isNetworkError: true,
    });
  }

  const method = options.method ?? 'GET';
  const headers = new Headers(options.headers);
  headers.set('Accept', 'application/json');

  const isMutation = MUTATION_METHODS.has(method);
  if (options.body !== undefined) {
    headers.set('Content-Type', 'application/json');
  }
  if (isMutation && !options.skipCsrf && inMemoryCsrfToken) {
    headers.set('X-CSRF-Token', inMemoryCsrfToken);
  }
  if (options.idempotencyKey) {
    headers.set('Idempotency-Key', options.idempotencyKey);
  }

  const controller = new AbortController();
  let timedOut = false;

  const onExternalAbort = () => {
    controller.abort(options.signal?.reason);
  };
  if (options.signal) {
    if (options.signal.aborted) {
      controller.abort(options.signal.reason);
    } else {
      options.signal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timeoutMs = options.timeoutMs ?? REQUEST_TIMEOUT_MS;
  const timeoutId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const reqSeq = nextRequestSeq++;
  let markedSlow = false;
  const coldStartId = window.setTimeout(() => {
    markedSlow = true;
    activeSlowRequests.add(reqSeq);
    notifyColdStart();
  }, COLD_START_THRESHOLD_MS);

  try {
    const response = await fetch(path, {
      method,
      headers,
      credentials: 'same-origin',
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    return response;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }

    if (timedOut) {
      throw new ApiError({
        status: 0,
        code: 'REQUEST_TIMEOUT',
        message: TIMEOUT_ERROR_MESSAGE,
        isTimeout: true,
        isNetworkError: true,
      });
    }

    if (options.signal?.aborted) {
      throw error;
    }

    throw new ApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: NETWORK_ERROR_MESSAGE,
      isNetworkError: true,
    });
  } finally {
    window.clearTimeout(timeoutId);
    window.clearTimeout(coldStartId);
    if (options.signal) {
      options.signal.removeEventListener('abort', onExternalAbort);
    }
    if (markedSlow) {
      activeSlowRequests.delete(reqSeq);
      notifyColdStart();
    }
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const response = await executeFetch(path, options);
  if (response.status === 204) {
    return undefined as T;
  }
  const contentType = response.headers.get('Content-Type') ?? '';
  if (!contentType.includes('application/json')) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function apiRequestRaw(
  path: string,
  options: RequestOptions = {},
): Promise<Response> {
  return executeFetch(path, options);
}

export const apiClient = {
  get<T>(path: string, options: Omit<RequestOptions, 'method' | 'body'> = {}) {
    return apiRequest<T>(path, { ...options, method: 'GET' });
  },
  post<T>(
    path: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ) {
    return apiRequest<T>(path, { ...options, method: 'POST', body });
  },
  put<T>(
    path: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ) {
    return apiRequest<T>(path, { ...options, method: 'PUT', body });
  },
  patch<T>(
    path: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ) {
    return apiRequest<T>(path, { ...options, method: 'PATCH', body });
  },
  delete<T>(
    path: string,
    body?: unknown,
    options: Omit<RequestOptions, 'method' | 'body'> = {},
  ) {
    return apiRequest<T>(path, { ...options, method: 'DELETE', body });
  },
  getRaw(path: string, options: Omit<RequestOptions, 'method' | 'body'> = {}) {
    return apiRequestRaw(path, { ...options, method: 'GET' });
  },
};
