import { apiClient, createIdempotencyKey } from '@/shared/api';
import type {
  DeleteAccountRequest,
  EndPairResponse,
  HomeResponse,
  ProfileResponse,
  PushConfigResponse,
  PushPreferencesResponse,
  PushStatusResponse,
  PushSubscriptionRequest,
  PushSubscriptionResponse,
  UpdateProfileRequest,
} from '@/shared/api';

export function getHomeForPrivacy(
  signal?: AbortSignal,
): Promise<HomeResponse> {
  return apiClient.get<HomeResponse>('/api/v1/home', { signal });
}

export function updateProfile(
  payload: UpdateProfileRequest,
): Promise<ProfileResponse> {
  return apiClient.patch<ProfileResponse>('/api/v1/auth/me', payload);
}

export function logoutAccount(): Promise<void> {
  return apiClient.post<void>('/api/v1/auth/logout');
}

export function endPair(
  pairId: string,
  idempotencyKey = createIdempotencyKey(),
): Promise<EndPairResponse> {
  return apiClient.post<EndPairResponse>(
    `/api/v1/pairs/${encodeURIComponent(pairId)}/end`,
    { confirm: true },
    { idempotencyKey },
  );
}

export async function exportPrivacyData(): Promise<{
  blob: Blob;
  filename: string;
}> {
  const response = await apiClient.getRaw('/api/v1/privacy/export');
  const disposition = response.headers.get('Content-Disposition') ?? '';
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename = match?.[1]?.trim() || 'entre-nos-dados.json';
  const blob = await response.blob();
  return { blob, filename };
}

export function deleteAccount(
  payload: DeleteAccountRequest,
  idempotencyKey = createIdempotencyKey(),
): Promise<void> {
  return apiClient.post<void>('/api/v1/privacy/delete-account', payload, {
    idempotencyKey,
  });
}

export function getPushConfig(signal?: AbortSignal): Promise<PushConfigResponse> {
  return apiClient.get<PushConfigResponse>('/api/v1/push/config', { signal });
}

export function getPushStatusForPrivacy(
  signal?: AbortSignal,
): Promise<PushStatusResponse> {
  return apiClient.get<PushStatusResponse>('/api/v1/push/status', { signal });
}

export function savePushSubscription(
  payload: PushSubscriptionRequest,
): Promise<PushSubscriptionResponse> {
  return apiClient.post<PushSubscriptionResponse>(
    '/api/v1/push/subscriptions',
    payload,
  );
}

export function updatePushPreferences(
  discreetMode: boolean,
): Promise<PushPreferencesResponse> {
  return apiClient.patch<PushPreferencesResponse>(
    '/api/v1/push/preferences',
    { discreet_mode: discreetMode },
  );
}

export function removePushSubscription(endpoint?: string | null): Promise<void> {
  return apiClient.delete<void>(
    '/api/v1/push/subscriptions',
    endpoint ? { endpoint } : undefined,
  );
}
