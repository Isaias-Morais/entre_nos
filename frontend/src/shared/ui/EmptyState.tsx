import type { ReactNode } from 'react';

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className = '',
}: EmptyStateProps) {
  return (
    <div
      className={[
        'flex flex-col items-center justify-center rounded-2xl border border-subtle bg-surface px-5 py-8 text-center shadow-card',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {icon ? (
        <div
          className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-app text-secondary"
          aria-hidden="true"
        >
          {icon}
        </div>
      ) : null}
      <h2 className="text-[17px] font-semibold leading-snug text-primary">
        {title}
      </h2>
      <p className="mt-1.5 max-w-[32ch] text-sm leading-relaxed text-secondary">
        {description}
      </p>
      {action ? <div className="mt-4 w-full max-w-[260px]">{action}</div> : null}
    </div>
  );
}
