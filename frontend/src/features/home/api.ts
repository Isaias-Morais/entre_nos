import { apiClient, createIdempotencyKey } from '@/shared/api';
import type {
  HomeResponse,
  PlannedMeetingResponse,
  PutPlannedMeetingRequest,
} from '@/shared/api';

export function getHome(signal?: AbortSignal): Promise<HomeResponse> {
  return apiClient.get<HomeResponse>('/api/v1/home', { signal });
}

export function putPlannedMeeting(
  payload: PutPlannedMeetingRequest,
  idempotencyKey = createIdempotencyKey(),
): Promise<PlannedMeetingResponse> {
  return apiClient.put<PlannedMeetingResponse>(
    '/api/v1/pairs/active/planned-meeting',
    payload,
    { idempotencyKey },
  );
}

export function deletePlannedMeeting(
  version: number,
  idempotencyKey = createIdempotencyKey(),
): Promise<PlannedMeetingResponse> {
  return apiClient.delete<PlannedMeetingResponse>(
    '/api/v1/pairs/active/planned-meeting',
    { version },
    { idempotencyKey },
  );
}
