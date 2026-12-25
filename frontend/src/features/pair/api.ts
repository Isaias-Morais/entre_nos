import { apiClient } from '@/shared/api';
import type {
  AcceptInviteRequest,
  AcceptInviteResponse,
  CreateInviteResponse,
  CurrentInviteResponse,
  InvitePreviewResponse,
} from '@/shared/api';

export function createInvite(
  idempotencyKey: string,
): Promise<CreateInviteResponse> {
  return apiClient.post<CreateInviteResponse>('/api/v1/invites', undefined, {
    idempotencyKey,
  });
}

export function getCurrentInvite(): Promise<CurrentInviteResponse> {
  return apiClient.get<CurrentInviteResponse>('/api/v1/invites/current');
}

export function cancelInvite(inviteId: string): Promise<void> {
  return apiClient.delete<void>(
    `/api/v1/invites/${encodeURIComponent(inviteId)}`,
  );
}

export function previewInvite(token: string): Promise<InvitePreviewResponse> {
  return apiClient.post<InvitePreviewResponse>('/api/v1/invites/preview', {
    token,
  });
}

export function acceptInvite(
  payload: AcceptInviteRequest,
  idempotencyKey: string,
): Promise<AcceptInviteResponse> {
  return apiClient.post<AcceptInviteResponse>('/api/v1/invites/accept', payload, {
    idempotencyKey,
  });
}
