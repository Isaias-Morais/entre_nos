import { apiClient } from '@/shared/api';
import type {
  AuthSessionResponse,
  LoginRequest,
  ProfileResponse,
  RegisterRequest,
  UpdateProfileRequest,
} from '@/shared/api';

export const PRIVACY_POLICY_VERSION = '2026-12-24';

export function registerAccount(
  payload: RegisterRequest,
): Promise<AuthSessionResponse> {
  return apiClient.post<AuthSessionResponse>('/api/v1/auth/register', payload, {
    skipCsrf: true,
  });
}

export function loginAccount(
  payload: LoginRequest,
): Promise<AuthSessionResponse> {
  return apiClient.post<AuthSessionResponse>('/api/v1/auth/login', payload, {
    skipCsrf: true,
  });
}

export function logoutAccount(): Promise<void> {
  return apiClient.post<void>('/api/v1/auth/logout');
}

export function getMe(): Promise<AuthSessionResponse> {
  return apiClient.get<AuthSessionResponse>('/api/v1/auth/me');
}

export function updateProfile(
  payload: UpdateProfileRequest,
): Promise<ProfileResponse> {
  return apiClient.patch<ProfileResponse>('/api/v1/auth/me', payload);
}
