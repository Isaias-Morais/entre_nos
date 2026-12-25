import {
  createContext,
  createElement,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { purgeUserCaches } from '../pwa/offlineSnapshot';
import { apiClient, clearAuthMemory, isApiError, setCsrfToken } from './apiClient';
import type { AuthSessionResponse, UserResponse } from './types';

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated';

export interface AuthSessionContextValue {
  user: UserResponse | null;
  status: AuthStatus;
  serverNowUtc: string | null;
  setAuthenticatedSession: (session: AuthSessionResponse) => void;
  setUser: (user: UserResponse | null) => void;
  clearSession: () => Promise<void>;
  refreshSession: () => Promise<AuthSessionResponse | null>;
}

const AuthSessionContext = createContext<AuthSessionContextValue | null>(null);

export interface AuthSessionProviderProps {
  children: ReactNode;
  autoRefresh?: boolean;
}

export function AuthSessionProvider({
  children,
  autoRefresh = true,
}: AuthSessionProviderProps) {
  const [user, setUserState] = useState<UserResponse | null>(null);
  const [status, setStatus] = useState<AuthStatus>(
    autoRefresh ? 'loading' : 'unauthenticated',
  );
  const [serverNowUtc, setServerNowUtc] = useState<string | null>(null);

  const setAuthenticatedSession = useCallback((session: AuthSessionResponse) => {
    setCsrfToken(session.csrf_token);
    setUserState(session.user);
    setServerNowUtc(session.server_now_utc);
    setStatus('authenticated');
  }, []);

  const setUser = useCallback((nextUser: UserResponse | null) => {
    setUserState(nextUser);
    setStatus(nextUser ? 'authenticated' : 'unauthenticated');
  }, []);

  const clearSession = useCallback(async () => {
    clearAuthMemory();
    setUserState(null);
    setServerNowUtc(null);
    setStatus('unauthenticated');
    await purgeUserCaches();
  }, []);

  const refreshSession = useCallback(async (): Promise<AuthSessionResponse | null> => {
    try {
      const session = await apiClient.get<AuthSessionResponse>('/api/v1/auth/me');
      setAuthenticatedSession(session);
      return session;
    } catch (error) {
      if (isApiError(error) && error.status === 401) {
        clearAuthMemory();
        setUserState(null);
        setServerNowUtc(null);
        setStatus('unauthenticated');
        return null;
      }
      setStatus((prev) => (prev === 'loading' ? 'unauthenticated' : prev));
      return null;
    }
  }, [setAuthenticatedSession]);

  useEffect(() => {
    if (!autoRefresh) return;
    void refreshSession();
  }, [autoRefresh, refreshSession]);

  const value = useMemo<AuthSessionContextValue>(
    () => ({
      user,
      status,
      serverNowUtc,
      setAuthenticatedSession,
      setUser,
      clearSession,
      refreshSession,
    }),
    [
      user,
      status,
      serverNowUtc,
      setAuthenticatedSession,
      setUser,
      clearSession,
      refreshSession,
    ],
  );

  return createElement(AuthSessionContext.Provider, { value }, children);
}

export function useAuthSession(): AuthSessionContextValue {
  const context = useContext(AuthSessionContext);
  if (!context) {
    throw new Error(
      'useAuthSession deve ser usado dentro de AuthSessionProvider.',
    );
  }
  return context;
}
