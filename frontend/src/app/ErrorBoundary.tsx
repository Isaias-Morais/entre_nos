import { Component, type ReactNode } from 'react';
import { AppShell, Card, PrimaryButton } from '@/shared/ui';

export interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  private handleReload = () => {
    window.location.reload();
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <AppShell>
          <div className="flex flex-1 flex-col items-center justify-center py-6">
            <Card className="w-full text-center space-y-4">
              <div className="space-y-1.5">
                <h1 className="text-xl font-semibold text-primary">
                  Algo saiu do esperado
                </h1>
                <p className="text-sm leading-relaxed text-secondary">
                  Não foi possível mostrar esta tela agora. Seus dados continuam
                  seguros no servidor.
                </p>
              </div>
              <PrimaryButton onClick={this.handleReload}>
                Recarregar página
              </PrimaryButton>
            </Card>
          </div>
        </AppShell>
      );
    }

    return this.props.children;
  }
}
