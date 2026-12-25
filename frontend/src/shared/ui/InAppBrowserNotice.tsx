import { useState } from 'react';
import { Check, Copy, ExternalLink, X } from 'lucide-react';
import { detectInAppBrowser } from '../pwa/inAppBrowser';
import { Card } from './Card';
import { SecondaryButton } from './SecondaryButton';

export interface InAppBrowserNoticeProps {
  copyUrl?: string;
  forceShow?: boolean;
  className?: string;
}

export function InAppBrowserNotice({
  copyUrl,
  forceShow = false,
  className = '',
}: InAppBrowserNoticeProps) {
  const [dismissed, setDismissed] = useState(false);
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);

  const detectedBrowser = detectInAppBrowser();
  if (dismissed || (!forceShow && !detectedBrowser)) {
    return null;
  }

  const handleCopyLink = async () => {
    const targetUrl =
      copyUrl ??
      (typeof window !== 'undefined' ? window.location.href : '');
    if (!targetUrl) return;

    try {
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        await navigator.clipboard.writeText(targetUrl);
      } else {
        const helper = document.createElement('textarea');
        helper.value = targetUrl;
        helper.setAttribute('readonly', 'true');
        helper.className = 'sr-only';
        document.body.appendChild(helper);
        helper.select();
        document.execCommand('copy');
        document.body.removeChild(helper);
      }
      setCopied(true);
      setCopyError(false);
      window.setTimeout(() => setCopied(false), 3_000);
    } catch {
      setCopyError(true);
    }
  };

  return (
    <Card variant="info" className={className} role="region" aria-label="Aviso de navegador interno">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2 min-w-0">
          <ExternalLink className="h-5 w-5 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="min-w-0">
            <p className="text-sm font-semibold leading-snug">
              Abra no Safari ou Chrome
            </p>
            <p className="mt-1 text-sm leading-snug">
              {detectedBrowser
                ? `Você abriu pelo ${detectedBrowser}. Para usar câmera e login sem falhas, copie o link e abra no Safari ou Chrome.`
                : 'Para usar câmera e login sem falhas, abra no Safari ou Chrome.'}
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setDismissed(true)}
          aria-label="Fechar aviso"
          className="min-h-11 min-w-11 -mr-2 -mt-2 inline-flex items-center justify-center rounded-xl text-info-text hover:opacity-80"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <div className="mt-3 flex flex-col gap-1.5">
        <SecondaryButton onClick={() => void handleCopyLink()}>
          {copied ? (
            <>
              <Check className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Link copiado</span>
            </>
          ) : (
            <>
              <Copy className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Copiar link</span>
            </>
          )}
        </SecondaryButton>
        {copyError ? (
          <p className="text-xs font-medium text-danger-text" role="alert">
            Não foi possível copiar automaticamente. Copie o endereço direto da barra acima.
          </p>
        ) : null}
      </div>
    </Card>
  );
}
