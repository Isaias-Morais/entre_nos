import type { HTMLAttributes, ReactNode } from 'react';

export type CardVariant =
  | 'default'
  | 'info'
  | 'warning'
  | 'danger'
  | 'success'
  | 'offline';

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode;
  variant?: CardVariant;
}

const VARIANT_CLASSES: Record<CardVariant, string> = {
  default: 'bg-surface border-subtle text-primary shadow-card',
  info: 'bg-info-bg border-subtle text-info-text',
  warning: 'bg-warning-bg border-subtle text-warning-text',
  danger: 'bg-danger-bg border-subtle text-danger-text',
  success: 'bg-success-bg border-subtle text-success-text',
  offline: 'bg-offline-bg border-input text-offline-text',
};

export function Card({
  children,
  variant = 'default',
  className = '',
  ...rest
}: CardProps) {
  return (
    <div
      {...rest}
      className={[
        'rounded-2xl border p-4',
        VARIANT_CLASSES[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      {children}
    </div>
  );
}
