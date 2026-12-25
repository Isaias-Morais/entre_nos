import {
  apiClient,
  type HomeResponse,
  type ReunionCancelResponse,
  type ReunionConfirmRequest,
  type ReunionConfirmResponse,
  type ReunionSessionStartResponse,
  type ReunionSessionStatusResponse,
} from '@/shared/api';

export function getActiveHomeForReunion(): Promise<HomeResponse> {
  return apiClient.get<HomeResponse>('/api/v1/home');
}

export function startReunionSession(
  idempotencyKey: string,
): Promise<ReunionSessionStartResponse> {
  return apiClient.post<ReunionSessionStartResponse>(
    '/api/v1/reunion-sessions',
    undefined,
    { idempotencyKey },
  );
}

export function getReunionSessionStatus(
  sessionId: string,
): Promise<ReunionSessionStatusResponse> {
  return apiClient.get<ReunionSessionStatusResponse>(
    `/api/v1/reunion-sessions/${encodeURIComponent(sessionId)}`,
  );
}

export function confirmReunionSession(
  sessionId: string,
  payload: ReunionConfirmRequest,
  idempotencyKey: string,
): Promise<ReunionConfirmResponse> {
  return apiClient.post<ReunionConfirmResponse>(
    `/api/v1/reunion-sessions/${encodeURIComponent(sessionId)}/confirm`,
    payload,
    { idempotencyKey },
  );
}

export function cancelReunionSession(
  sessionId: string,
): Promise<ReunionCancelResponse> {
  return apiClient.post<ReunionCancelResponse>(
    `/api/v1/reunion-sessions/${encodeURIComponent(sessionId)}/cancel`,
  );
}
