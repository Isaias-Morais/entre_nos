import { lazy, Suspense, type ReactNode } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router';
import { useAuthSession } from '@/shared/api';
import { AppShell, Card, ColdStartNotice } from '@/shared/ui';
import { AuthPage, type AuthLocationState } from '@/features/auth';
import { HistoryPage, PreviousPairsPage } from '@/features/history';
import { HomePage } from '@/features/home';
import { ConnectPage, InvitePage } from '@/features/pair';
import { PrivacyPage } from '@/features/privacy';

const ReunionPage = lazy(() =>
  import('@/features/reunion').then((module) => ({
    default: module.ReunionPage,
  })),
);

function ReunionLoadingScreen() {
  return (
    <AppShell banner={<ColdStartNotice />}>
      <div className="flex flex-1 flex-col items-center justify-center py-6">
        <Card className="w-full text-center py-8" role="status" aria-live="polite">
          <p className="text-base font-medium text-primary">Reencontro</p>
          <p className="mt-1 text-sm text-secondary">Carregando…</p>
        </Card>
      </div>
    </AppShell>
  );
}

function SessionLoadingScreen() {
  return (
    <AppShell banner={<ColdStartNotice />}>
      <div className="flex flex-1 flex-col items-center justify-center py-6">
        <Card className="w-full text-center py-8">
          <p className="text-base font-medium text-primary">Entre Nós</p>
          <p className="mt-1 text-sm text-secondary">
            Verificando sua sessão…
          </p>
        </Card>
      </div>
    </AppShell>
  );
}

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { status } = useAuthSession();

  if (status === 'loading') {
    return <SessionLoadingScreen />;
  }

  if (status === 'unauthenticated') {
    return <Navigate to="/entrar" replace />;
  }

  return <>{children}</>;
}

function PublicOnlyRoute({ children }: { children: ReactNode }) {
  const { status } = useAuthSession();
  const location = useLocation();
  const locationState = (location.state as AuthLocationState | null) ?? null;

  if (status === 'loading') {
    return <SessionLoadingScreen />;
  }

  if (status === 'authenticated') {
    if (
      typeof locationState?.inviteToken === 'string' &&
      locationState.inviteToken.trim().length > 0
    ) {
      return (
        <Navigate
          to="/convite"
          replace
          state={{ inviteToken: locationState.inviteToken }}
        />
      );
    }
    return <Navigate to="/" replace />;
  }

  return <>{children}</>;
}

export function Router() {
  return (
    <BrowserRouter>
      <Routes>
        <Route
          path="/entrar"
          element={
            <PublicOnlyRoute>
              <AuthPage mode="login" />
            </PublicOnlyRoute>
          }
        />
        <Route
          path="/cadastro"
          element={
            <PublicOnlyRoute>
              <AuthPage mode="register" />
            </PublicOnlyRoute>
          }
        />
        <Route path="/convite" element={<InvitePage />} />
        <Route
          path="/conectar"
          element={
            <ProtectedRoute>
              <ConnectPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <HomePage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/reencontro"
          element={
            <ProtectedRoute>
              <Suspense fallback={<ReunionLoadingScreen />}>
                <ReunionPage />
              </Suspense>
            </ProtectedRoute>
          }
        />
        <Route
          path="/historico"
          element={
            <ProtectedRoute>
              <HistoryPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/vinculos-anteriores"
          element={
            <ProtectedRoute>
              <PreviousPairsPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/privacidade"
          element={
            <ProtectedRoute>
              <PrivacyPage />
            </ProtectedRoute>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
