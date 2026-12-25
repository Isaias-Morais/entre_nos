import { Sparkles } from 'lucide-react';

export interface ReunionBadge24hProps {
  visible?: boolean;
  label?: string;
  className?: string;
}

export function ReunionBadge24h({
  visible = true,
  label = 'Reencontro hoje!',
  className = '',
}: ReunionBadge24hProps) {
  if (!visible) return null;

  return (
    <span
      className={[
        'inline-flex items-center gap-1.5 rounded-full bg-badge-today-bg px-3 py-1 text-xs font-semibold text-badge-today-text',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
