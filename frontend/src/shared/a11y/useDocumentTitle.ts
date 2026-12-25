import { useEffect } from 'react';

const DEFAULT_DOCUMENT_TITLE = 'Entre Nós';

/**
 * Define título de aba discreto (`WIREFRAMES_AND_FLOWS.md` §1).
 * Nunca passe nomes de parceiro, contagens regressivas ou tokens.
 */
export function useDocumentTitle(title?: string): void {
  useEffect(() => {
    document.title =
      title && title.trim().length > 0 ? title.trim() : DEFAULT_DOCUMENT_TITLE;
  }, [title]);
}
