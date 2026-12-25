import { useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { LiveRegionProvider } from '@/shared/a11y';
import { AuthSessionProvider } from '@/shared/api';
import { ThemeProvider } from '@/shared/theme';
import { ErrorBoundary } from './ErrorBoundary';

export interface ProvidersProps {
  children: ReactNode;
}

function createAppQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: 1,
        refetchOnWindowFocus: false,
        staleTime: 10_000,
      },
      mutations: {
        // Zero UI otimista crítica e zero retry cego em mutações.
        retry: 0,
      },
    },
  });
}

export function Providers({ children }: ProvidersProps) {
  const [queryClient] = useState(createAppQueryClient);

  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          <LiveRegionProvider>
            <AuthSessionProvider>{children}</AuthSessionProvider>
          </LiveRegionProvider>
        </ThemeProvider>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
