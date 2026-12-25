import type { ErrorCode } from './types';

export const ERROR_CODE_MESSAGES: Record<ErrorCode, string> = {
  UNAUTHENTICATED:
    'Sua sessão expirou. Entre novamente para continuar.',
  CSRF_INVALID:
    'Não foi possível validar sua solicitação. Atualize a página e tente novamente.',
  FORBIDDEN:
    'Você não tem permissão para realizar esta ação.',
  NOT_FOUND:
    'Não encontramos o item solicitado.',
  VALIDATION_ERROR:
    'Confira os campos preenchidos e tente novamente.',
  RATE_LIMITED:
    'Muitas tentativas seguidas. Aguarde alguns instantes e tente de novo.',
  IDEMPOTENCY_CONFLICT:
    'Esta ação já foi recebida com dados diferentes. Atualize a tela e tente novamente.',
  INVALID_CREDENTIALS:
    'E-mail ou senha inválidos.',
  REGISTRATION_FAILED:
    'Não foi possível criar a conta agora. Confira os dados e tente novamente.',
  INVITE_INVALID_OR_EXPIRED:
    'Este link não é válido ou já expirou. Peça um novo ao seu par.',
  SELF_INVITE_NOT_ALLOWED:
    'Este convite foi criado por você. Envie o link para sua pessoa.',
  ALREADY_PAIRED:
    'Uma das contas já possui um vínculo ativo.',
  PAIR_NOT_ACTIVE:
    'Este vínculo não está mais ativo.',
  MEETING_VERSION_CONFLICT:
    'Seu par acabou de atualizar esta data. Confira a versão mais recente.',
  SESSION_ALREADY_OPEN:
    'Já existe uma confirmação de reencontro em andamento.',
  SESSION_NOT_OPEN:
    'Esta solicitação de reencontro já foi encerrada.',
  SESSION_EXPIRED:
    'O tempo acabou por segurança. Nenhum reencontro foi registrado.',
  SESSION_LOCKED_MAX_ATTEMPTS:
    'Muitas tentativas seguidas. Por segurança, esta confirmação foi encerrada.',
  SELF_CONFIRM_NOT_ALLOWED:
    'A confirmação precisa ser feita pela outra pessoa do vínculo.',
  INVALID_EVIDENCE:
    'O código informado ou o QR lido não corresponde. Confira e tente novamente.',
  REAUTHENTICATION_FAILED:
    'Senha atual incorreta. Nenhuma alteração foi feita.',
  SERVER_BUSY:
    'Muitas confirmações ao mesmo tempo agora. Tente novamente em instantes.',
  INTERNAL_ERROR:
    'Ocorreu um problema inesperado por aqui. Tente novamente em instantes.',
};

export const NETWORK_ERROR_MESSAGE =
  'A conexão oscilou por aqui. Sua tentativa está segura e não será duplicada.';

export const TIMEOUT_ERROR_MESSAGE =
  'O servidor demorou para responder. Verifique sua internet e tente novamente.';

export const OFFLINE_ERROR_MESSAGE =
  'Sem conexão com a internet. Esta ação precisa de internet para continuar.';

export function getMessageForErrorCode(
  code: string | undefined,
  fallback?: string,
): string {
  if (code && code in ERROR_CODE_MESSAGES) {
    return ERROR_CODE_MESSAGES[code as ErrorCode];
  }
  if (fallback && fallback.trim().length > 0) {
    return fallback;
  }
  return ERROR_CODE_MESSAGES.INTERNAL_ERROR;
}

export function extractRetryHint(retryAfterSeconds: number | null): string | null {
  if (retryAfterSeconds === null || !Number.isFinite(retryAfterSeconds) || retryAfterSeconds <= 0) {
    return null;
  }
  const rounded = Math.ceil(retryAfterSeconds);
  if (rounded === 1) return 'Tente novamente em 1 segundo.';
  if (rounded < 60) return `Tente novamente em ${rounded} segundos.`;
  const minutes = Math.ceil(rounded / 60);
  return minutes === 1
    ? 'Tente novamente em cerca de 1 minuto.'
    : `Tente novamente em cerca de ${minutes} minutos.`;
}
