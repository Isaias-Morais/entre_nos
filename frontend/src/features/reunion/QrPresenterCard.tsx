import { useMemo } from 'react';
import { RefreshCw, ShieldAlert } from 'lucide-react';
import { encode } from 'uqr';
import { Card, SecondaryButton } from '@/shared/ui';
import {
  formatShortCodeDisplay,
  QR_VISUAL_TTL_SECONDS,
} from './polling';

export interface QrPresenterCardProps {
  partnerDisplayName?: string | null;
  qrPayload: string | null;
  remainingSeconds: number;
  shortCode: string | null;
  cancelling?: boolean;
  offline?: boolean;
  onCancel: () => void | Promise<void>;
}

function buildQrSvgPath(matrix: boolean[][]): string {
  const commands: string[] = [];
  for (let y = 0; y < matrix.length; y += 1) {
    const row = matrix[y];
    if (!row) continue;
    for (let x = 0; x < row.length; x += 1) {
      if (row[x]) {
        commands.push(`M${x} ${y}h1v1h-1z`);
      }
    }
  }
  return commands.join('');
}

export function QrPresenterCard({
  partnerDisplayName,
  qrPayload,
  remainingSeconds,
  shortCode,
  cancelling = false,
  offline = false,
  onCancel,
}: QrPresenterCardProps) {
  const clampedRemaining = Math.max(
    0,
    Math.min(QR_VISUAL_TTL_SECONDS, Math.round(remainingSeconds)),
  );

  const qrData = useMemo(() => {
    if (!qrPayload) return null;
    try {
      const encoded = encode(qrPayload, { ecc: 'M', border: 0 });
      return {
        size: encoded.size,
        path: buildQrSvgPath(encoded.data),
      };
    } catch {
      return null;
    }
  }, [qrPayload]);

  const title = partnerDisplayName
    ? `Mostre este QR para ${partnerDisplayName}`
    : 'Mostre este QR para seu par';

  return (
    <Card className="space-y-4">
      <div className="text-center">
        <h2 className="text-[17px] font-semibold leading-snug text-primary break-words">
          {title}
        </h2>
      </div>

      {/* Quiet zone >= 16 px (p-4) e contraste #000000 / #FFFFFF fixo nos 2 temas */}
      <div className="qr-surface mx-auto aspect-square w-full max-w-[260px] rounded-2xl p-4 flex items-center justify-center">
        {qrData ? (
          <svg
            viewBox={`0 0 ${qrData.size} ${qrData.size}`}
            role="img"
            aria-label="QR Code dinâmico de reencontro"
            shapeRendering="crispEdges"
            className="block h-full w-full"
          >
            <rect width={qrData.size} height={qrData.size} fill="#FFFFFF" />
            <path d={qrData.path} fill="#000000" />
          </svg>
        ) : (
          <div className="flex flex-col items-center justify-center gap-2 text-center text-sm font-medium text-qr-fg">
            <RefreshCw
              className="h-6 w-6 animate-spin motion-reduce:animate-none"
              aria-hidden="true"
            />
            <span>Gerando novo QR…</span>
          </div>
        )}
      </div>

      <div className="space-y-2">
        <div className="flex items-center justify-between text-sm font-medium text-secondary">
          <span>
            Novo QR em{' '}
            <span className="tabular-nums text-primary">{clampedRemaining} s</span>
          </span>
          <span className="text-xs tabular-nums">
            Ciclo de {QR_VISUAL_TTL_SECONDS} s
          </span>
        </div>
        <progress
          max={QR_VISUAL_TTL_SECONDS}
          value={clampedRemaining}
          aria-label={`Tempo restante para atualização do QR Code: ${clampedRemaining} segundos`}
          className="qr-progress w-full"
        />
        <p className="text-sm leading-relaxed text-secondary">
          Mostre esta tela apenas para o seu par. Aumente o brilho se o leitor
          tiver dificuldade.
        </p>
      </div>

      <div className="border-t border-subtle pt-4 space-y-2">
        {shortCode ? (
          <>
            <p className="text-sm font-medium text-secondary">
              Ou informe o código curto:
            </p>
            <div
              className="rounded-xl border border-input bg-app px-4 py-3 text-center font-mono text-2xl font-bold tracking-widest text-primary tabular-nums select-all"
              aria-label={`Código curto: ${formatShortCodeDisplay(shortCode)}`}
            >
              {formatShortCodeDisplay(shortCode)}
            </div>
          </>
        ) : (
          <div
            role="note"
            className="flex items-start gap-2 rounded-xl bg-info-bg px-3 py-2.5 text-sm leading-snug text-info-text"
          >
            <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Por segurança, o código curto sumiu ao recarregar. Se precisar,
              cancele e gere um novo em 1 toque.
            </span>
          </div>
        )}
      </div>

      <SecondaryButton
        onClick={() => void onCancel()}
        loading={cancelling}
        loadingLabel="Cancelando…"
        disabled={offline}
      >
        {offline ? 'Requer internet para cancelar' : 'Cancelar solicitação'}
      </SecondaryButton>
    </Card>
  );
}
