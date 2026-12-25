import type { ReactNode } from 'react';

export interface AppShellProps {
  children: ReactNode;
  banner?: ReactNode;
  header?: ReactNode;
  footer?: ReactNode;
  className?: string;
}

export function AppShell({
  children,
  banner,
  header,
  footer,
  className = '',
}: AppShellProps) {
  return (
    <div className="min-h-dvh bg-app text-primary safe-area-shell flex flex-col">
      {banner ? <div className="w-full max-w-app mx-auto px-4 pt-2">{banner}</div> : null}
      {header ? (
        <header className="w-full max-w-app mx-auto px-4 pt-3 pb-2">
          {header}
        </header>
      ) : null}
      <main
        className={[
          'w-full max-w-app mx-auto px-4 py-4 flex-1 flex flex-col',
          className,
        ]
          .filter(Boolean)
          .join(' ')}
      >
        {children}
      </main>
      {footer ? (
        <footer className="w-full max-w-app mx-auto px-4 pt-2 pb-4">
          {footer}
        </footer>
      ) : null}
    </div>
  );
}
