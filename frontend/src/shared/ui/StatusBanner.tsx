import type { ReactNode } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Cloud,
  Info,
  RefreshCw,
  WifiOff,
  XCircle,
} from 'lucide-react';

export type StatusBannerVariant =
  | 'online'
  | 'syncing'
  | 'offline'
  | 'info'
  | 'warning'
  | 'danger'
  | 'success';

export interface StatusBannerProps {
  variant: StatusBannerVariant;
  message: string;
  action?: ReactNode;
  className?: string;
  politeness?: 'polite' | 'assertive' | 'off';
}

const VARIANT_CLASSES: Record<StatusBannerVariant, string> = {
  online: 'bg-surface border-subtle text-secondary',
  syncing: 'bg-info-bg border-subtle text-info-text',
  offline: 'bg-offline-bg border-input text-offline-text',
  info: 'bg-info-bg border-subtle text-info-text',
  warning: 'bg-warning-bg border-subtle text-warning-text',
  danger: 'bg-danger-bg border-subtle text-danger-text',
  success: 'bg-success-bg border-subtle text-success-text',
};

function renderIcon(variant: StatusBannerVariant) {
  switch (variant) {
    case 'online':
      return <Cloud className="h-4 w-4 shrink-0" aria-hidden="true" />;
    case 'syncing':
      return (
        <RefreshCw
          className="h-4 w-4 shrink-0 animate-spin motion-reduce:animate-none"
          aria-hidden="true"
        />
      );
    case 'offline':
      return <WifiOff className="h-4 w-4 shrink-0" aria-hidden="true" />;
    case 'warning':
      return <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />;
    case 'danger':
      return <XCircle className="h-4 w-4 shrink-0" aria-hidden="true" />;
    case 'success':
      return <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />;
    case 'info':
    default:
      return <Info className="h-4 w-4 shrink-0" aria-hidden="true" />;
  }
}

export function StatusBanner({
  variant,
  message,
  action,
  className = '',
  politeness,
}: StatusBannerProps) {
  const effectivePoliteness =
    politeness ??
    (variant === 'offline' || variant === 'danger' ? 'assertive' : 'polite');

  const role =
    effectivePoliteness === 'off'
      ? undefined
      : effectivePoliteness === 'assertive'
        ? 'alert'
        : 'status';

  return (
    <div
      role={role}
      aria-live={effectivePoliteness === 'off' ? undefined : effectivePoliteness}
      className={[
        'min-h-[40px] flex items-center justify-between gap-2 rounded-xl border px-3 py-2 text-sm font-medium',
        VARIANT_CLASSES[variant],
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <div className="flex items-center gap-2 min-w-0">
        {renderIcon(variant)}
        <span className="min-w-0 break-words leading-snug">{message}</span>
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}
