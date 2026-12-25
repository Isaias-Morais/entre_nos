import {
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
} from 'react';
import {
  Camera,
  CameraOff,
  Keyboard,
  Loader2,
  RefreshCw,
  X,
} from 'lucide-react';
import type QrScannerType from 'qr-scanner';
import { PrimaryButton, SecondaryButton } from '@/shared/ui';

type ScannerStep =
  | 'permission-explain'
  | 'scanning'
  | 'qr-rotated'
  | 'denied-fallback';

export interface QrScannerSheetProps {
  open: boolean;
  onClose: () => void;
  onSwitchToShortCode: () => void;
  onDecoded: (qrPayload: string) => void;
  disabled?: boolean;
  busy?: boolean;
  rotatedNotice?: boolean;
  onClearRotatedNotice?: () => void;
}

const FOCUSABLE_SELECTOR =
  'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function QrScannerSheet({
  open,
  onClose,
  onSwitchToShortCode,
  onDecoded,
  disabled = false,
  busy = false,
  rotatedNotice = false,
  onClearRotatedNotice,
}: QrScannerSheetProps) {
  const [step, setStep] = useState<ScannerStep>('permission-explain');
  const [cameraStarting, setCameraStarting] = useState(false);

  const dialogRef = useRef<HTMLDivElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const scannerRef = useRef<QrScannerType | null>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);
  const decodeHandledRef = useRef(false);
  const onDecodedRef = useRef(onDecoded);

  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    onDecodedRef.current = onDecoded;
  }, [onDecoded]);

  /* Reseta estado e gerencia foco ao abrir/fechar o modal */
  useEffect(() => {
    if (!open) {
      if (scannerRef.current) {
        scannerRef.current.destroy();
        scannerRef.current = null;
      }
      setCameraStarting(false);
      setStep('permission-explain');
      decodeHandledRef.current = false;
      return;
    }

    previouslyFocusedRef.current =
      document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;

    if (rotatedNotice) {
      setStep('qr-rotated');
    }

    const focusTimer = window.setTimeout(() => {
      const dialog = dialogRef.current;
      if (!dialog) return;
      const focusable = dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR);
      const first = focusable[0];
      if (first) {
        first.focus();
      } else {
        dialog.focus();
      }
    }, 0);

    return () => {
      window.clearTimeout(focusTimer);
      previouslyFocusedRef.current?.focus();
    };
  }, [open, rotatedNotice]);

  /* Carregamento estritamente lazy de qr-scanner somente ao clicar "Permitir câmera" */
  useEffect(() => {
    if (!open || step !== 'scanning' || busy || disabled) {
      return;
    }

    const videoElement = videoRef.current;
    if (!videoElement) {
      return;
    }

    let cancelled = false;
    let localScanner: QrScannerType | null = null;
    decodeHandledRef.current = false;
    setCameraStarting(true);

    const startScanner = async () => {
      try {
        const qrScannerModule = await import('qr-scanner');
        if (cancelled) return;

        const QrScanner = qrScannerModule.default;
        const scanner = new QrScanner(
          videoElement,
          (result) => {
            if (cancelled || decodeHandledRef.current) return;
            const raw = typeof result === 'string' ? result : result.data;
            const trimmed = raw.trim();
            if (!trimmed) return;
            decodeHandledRef.current = true;
            scanner.stop();
            onDecodedRef.current(trimmed);
          },
          {
            preferredCamera: 'environment',
            maxScansPerSecond: 6,
            returnDetailedScanResult: true,
            onDecodeError: () => {
              // Silencioso enquanto nenhum QR estiver enquadrado.
            },
          },
        );

        localScanner = scanner;
        scannerRef.current = scanner;

        await scanner.start();
        if (cancelled) {
          scanner.destroy();
          if (scannerRef.current === scanner) {
            scannerRef.current = null;
          }
          return;
        }
        setCameraStarting(false);
      } catch {
        if (localScanner) {
          localScanner.destroy();
          if (scannerRef.current === localScanner) {
            scannerRef.current = null;
          }
          localScanner = null;
        }
        if (!cancelled) {
          setCameraStarting(false);
          setStep('denied-fallback');
        }
      }
    };

    void startScanner();

    return () => {
      cancelled = true;
      if (localScanner) {
        localScanner.destroy();
        if (scannerRef.current === localScanner) {
          scannerRef.current = null;
        }
        localScanner = null;
      }
    };
  }, [open, step, busy, disabled]);

  if (!open) return null;

  const stopAndClose = () => {
    if (scannerRef.current) {
      scannerRef.current.destroy();
      scannerRef.current = null;
    }
    onClose();
  };

  const handleSwitchToShortCode = () => {
    if (scannerRef.current) {
      scannerRef.current.destroy();
      scannerRef.current = null;
    }
    onClearRotatedNotice?.();
    onSwitchToShortCode();
  };

  const handleRetryCamera = () => {
    onClearRotatedNotice?.();
    setStep('scanning');
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Escape') {
      if (busy) return;
      event.preventDefault();
      stopAndClose();
      return;
    }

    if (event.key !== 'Tab') return;
    const dialog = dialogRef.current;
    if (!dialog) return;

    const focusable = Array.from(
      dialog.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
    );
    if (focusable.length === 0) return;

    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (!first || !last) return;

    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-black/55 p-4 pb-safe"
      onClick={(event) => {
        if (event.target === event.currentTarget && !busy) {
          stopAndClose();
        }
      }}
    >
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descriptionId}
        tabIndex={-1}
        onKeyDown={handleKeyDown}
        className="w-full max-w-app rounded-2xl border border-subtle bg-surface p-5 text-primary shadow-card space-y-4"
      >
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <h2
              id={titleId}
              className="text-lg font-semibold leading-snug text-primary"
            >
              Ler QR Code do reencontro
            </h2>
          </div>
          <button
            type="button"
            onClick={stopAndClose}
            disabled={busy}
            aria-label="Fechar leitor de QR Code"
            className="min-h-11 min-w-11 -mr-2 -mt-2 inline-flex items-center justify-center rounded-xl text-secondary hover:bg-app hover:text-primary disabled:opacity-60"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        {step === 'permission-explain' ? (
          <div className="space-y-4">
            <div className="flex flex-col items-center gap-3 rounded-2xl bg-info-bg p-5 text-center text-info-text">
              <Camera className="h-8 w-8 shrink-0" aria-hidden="true" />
              <p
                id={descriptionId}
                className="text-sm font-medium leading-relaxed"
              >
                Usamos a câmera só agora para ler o QR. Nada é salvo ou enviado.
              </p>
            </div>

            <div className="flex flex-col gap-2">
              <PrimaryButton
                onClick={handleRetryCamera}
                disabled={disabled || busy}
              >
                Permitir câmera
              </PrimaryButton>
              <SecondaryButton onClick={handleSwitchToShortCode} disabled={busy}>
                <Keyboard className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Digitar código curto</span>
              </SecondaryButton>
            </div>
          </div>
        ) : null}

        {step === 'scanning' ? (
          <div className="space-y-4">
            <p id={descriptionId} className="text-sm text-secondary text-center">
              {cameraStarting
                ? 'Abrindo câmera…'
                : 'Aponte a câmera para o QR Code na tela do seu par.'}
            </p>

            <div className="relative mx-auto aspect-square w-full max-w-[280px] overflow-hidden rounded-2xl border border-input bg-black">
              <video
                ref={videoRef}
                playsInline
                muted
                autoPlay
                className="block h-full w-full object-cover"
              />
              {/* Moldura estática Tailwind (zero style inline / zero innerHTML) */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0 flex items-center justify-center p-8"
              >
                <div className="h-full w-full rounded-2xl border-2 border-white/80" />
              </div>
              {cameraStarting ? (
                <div
                  aria-live="polite"
                  className="pointer-events-none absolute inset-0 flex items-center justify-center bg-black/60 text-white"
                >
                  <Loader2
                    className="h-7 w-7 animate-spin motion-reduce:animate-none"
                    aria-hidden="true"
                  />
                </div>
              ) : null}
            </div>

            <SecondaryButton onClick={handleSwitchToShortCode} disabled={busy}>
              <Keyboard className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>Digitar código curto</span>
            </SecondaryButton>
          </div>
        ) : null}

        {step === 'qr-rotated' ? (
          <div className="space-y-4">
            <div className="flex flex-col items-center gap-3 rounded-2xl bg-warning-bg p-5 text-center text-warning-text">
              <RefreshCw className="h-7 w-7 shrink-0" aria-hidden="true" />
              <p
                id={descriptionId}
                className="text-sm font-medium leading-relaxed"
              >
                O QR acabou de atualizar. Escaneie novamente ou use o código
                curto.
              </p>
            </div>

            <div className="flex flex-col gap-2">
              <PrimaryButton
                onClick={handleRetryCamera}
                disabled={disabled || busy}
              >
                Escanear novamente
              </PrimaryButton>
              <SecondaryButton onClick={handleSwitchToShortCode} disabled={busy}>
                <Keyboard className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>Digitar código curto</span>
              </SecondaryButton>
            </div>
          </div>
        ) : null}

        {step === 'denied-fallback' ? (
          <div className="space-y-4">
            <div className="flex flex-col items-center gap-3 rounded-2xl bg-warning-bg p-5 text-center text-warning-text">
              <CameraOff className="h-7 w-7 shrink-0" aria-hidden="true" />
              <div id={descriptionId} className="space-y-1.5">
                <p className="text-sm font-semibold leading-relaxed">
                  Sem acesso à câmera. Você pode confirmar digitando o código
                  curto.
                </p>
                <p className="text-xs leading-relaxed">
                  Se quiser usar a câmera depois, libere a permissão nos Ajustes
                  do navegador ou do aparelho.
                </p>
              </div>
            </div>

            <div className="flex flex-col gap-2">
              <PrimaryButton onClick={handleSwitchToShortCode} disabled={busy}>
                Digitar código curto
              </PrimaryButton>
              <SecondaryButton
                onClick={handleRetryCamera}
                disabled={disabled || busy}
              >
                Tentar câmera novamente
              </SecondaryButton>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
