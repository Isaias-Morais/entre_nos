import { Link } from 'react-router';
import { ArrowLeft, QrCode } from 'lucide-react';
import { useDocumentTitle, useRouteFocus } from '@/shared/a11y';
import { AppShell, Card } from '@/shared/ui';

export function ReunionPlaceholderPage() {
  useDocumentTitle('Reencontro — Entre Nós');
  const headingRef = useRouteFocus<HTMLHeadingElement>('reunion');

  return (
    <AppShell
      header={
        <div className="flex items-center justify-between gap-2">
          <Link
            to="/"
            className="min-h-11 min-w-11 inline-flex items-center gap-1.5 rounded-xl px-2 text-sm font-medium text-secondary hover:text-primary"
          >
            <ArrowLeft className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Voltar</span>
          </Link>
          <span className="text-sm font-semibold text-primary">Reencontro</span>
          <div className="w-11" aria-hidden="true" />
        </div>
      }
    >
      <div className="flex flex-1 flex-col items-center justify-center py-4">
        <Card className="w-full text-center space-y-4">
          <div
            className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-info-bg text-info-text"
            aria-hidden="true"
          >
            <QrCode className="h-7 w-7" />
          </div>

          <div className="space-y-2">
            <h1
              ref={headingRef}
              className="text-xl font-semibold text-primary"
            >
              Confirmação presencial em breve
            </h1>
            <p className="text-sm leading-relaxed text-secondary">
              O ritual de reencontro com QR Code dinâmico e código curto de 8
              caracteres será ativado na próxima etapa (Fase 12).
            </p>
            <p className="text-sm leading-relaxed text-secondary">
              Por enquanto, vocês já podem combinar a próxima data, acompanhar o
              contador e consultar o histórico.
            </p>
          </div>

          <Link
            to="/"
            className="min-h-12 w-full inline-flex items-center justify-center rounded-xl bg-accent-primary px-4 py-3 text-base font-semibold text-on-accent transition-colors hover:bg-accent-primary-hover motion-reduce:transition-none"
          >
            Voltar ao início
          </Link>
        </Card>
      </div>
    </AppShell>
  );
}
