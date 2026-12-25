import { useEffect, useState } from 'react';
import { Clock } from 'lucide-react';
import { subscribeColdStart } from '../api/apiClient';

export interface ColdStartNoticeProps {
  message?: string;
  forceVisible?: boolean;
  className?: string;
}

export function ColdStartNotice({
  message = 'Acordando o servidor, só um instante…',
  forceVisible = false,
  className = '',
}: ColdStartNoticeProps) {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    return subscribeColdStart(setIsSlow);
  }, []);

  const visible = forceVisible || isSlow;
  if (!visible) return null;

  return (
    <div
      role="status"
      aria-live="polite"
      className={[
        'min-h-[40px] flex items-center gap-2 rounded-xl border border-subtle bg-warning-bg px-3 py-2 text-sm font-medium text-warning-text',
        className,
      ]
        .filter(Boolean)
        .join(' ')}
    >
      <Clock className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}
