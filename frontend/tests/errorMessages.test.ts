import { describe, expect, it } from 'vitest';
import {
  ERROR_CODE_MESSAGES,
  ERROR_CODES,
  extractRetryHint,
  getMessageForErrorCode,
} from '@/shared/api';

describe('errorMessages', () => {
  it('cobre todos os 23 códigos canônicos com mensagens humanas em pt-BR', () => {
    expect(ERROR_CODES).toHaveLength(23);

    for (const code of ERROR_CODES) {
      const message = ERROR_CODE_MESSAGES[code];
      expect(typeof message).toBe('string');
      expect(message.trim().length).toBeGreaterThan(8);
      // Nunca expõe jargão interno, SQL ou stack trace
      expect(message).not.toMatch(/traceback|sqlalchemy|select\s+\*|postgres/i);
      expect(getMessageForErrorCode(code)).toBe(message);
    }
  });

  it('usa fallback seguro para códigos desconhecidos', () => {
    expect(getMessageForErrorCode('UNKNOWN_CUSTOM', 'Aviso seguro.')).toBe(
      'Aviso seguro.',
    );
    expect(getMessageForErrorCode('UNKNOWN_CUSTOM')).toBe(
      ERROR_CODE_MESSAGES.INTERNAL_ERROR,
    );
  });

  it('formata dica de Retry-After corretamente', () => {
    expect(extractRetryHint(null)).toBeNull();
    expect(extractRetryHint(0)).toBeNull();
    expect(extractRetryHint(1)).toBe('Tente novamente em 1 segundo.');
    expect(extractRetryHint(12.2)).toBe('Tente novamente em 13 segundos.');
    expect(extractRetryHint(60)).toBe('Tente novamente em cerca de 1 minuto.');
    expect(extractRetryHint(125)).toBe('Tente novamente em cerca de 3 minutos.');
  });
});
