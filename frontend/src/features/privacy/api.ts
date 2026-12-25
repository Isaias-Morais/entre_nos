import { apiClient, createIdempotencyKey } from '@/shared/api';
import type {
  DeleteAccountRequest,
  EndPairResponse,
  HomeResponse,
  ProfileResponse,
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
