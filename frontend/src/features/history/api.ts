import { apiClient } from '@/shared/api';
import type {
  HomeResponse,
  PreviousPairsResponse,
  ReunionListResponse,
} from '@/shared/api';

export function getActiveHomeForHistory(
  signal?: AbortSignal,
): Promise<HomeResponse> {
  return apiClient.get<HomeResponse>('/api/v1/home', { signal });
}

export function getPairReunions(
  pairId: string,
  page = 1,
  limit = 20,
  signal?: AbortSignal,
): Promise<ReunionListResponse> {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
  });
  return apiClient.get<ReunionListResponse>(
    `/api/v1/pairs/${encodeURIComponent(pairId)}/reunions?${params.toString()}`,
    { signal },
  );
}

export function getPreviousPairs(
  page = 1,
  limit = 20,
  signal?: AbortSignal,
): Promise<PreviousPairsResponse> {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
  });
  return apiClient.get<PreviousPairsResponse>(
    `/api/v1/pairs/previous?${params.toString()}`,
    { signal },
  );
}
