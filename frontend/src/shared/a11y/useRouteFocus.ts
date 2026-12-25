import { useEffect, useRef, type RefObject } from 'react';

/**
 * Move o foco programático para o título `<h1>` da rota em navegações SPA,
 * preservando orientação para leitores de tela.
 */
export function useRouteFocus<T extends HTMLElement = HTMLHeadingElement>(
  triggerKey?: string,
): RefObject<T | null> {
  const headingRef = useRef<T | null>(null);

  useEffect(() => {
    const element = headingRef.current;
    if (!element) return;
    if (!element.hasAttribute('tabindex')) {
      element.setAttribute('tabindex', '-1');
    }
    element.focus({ preventScroll: true });
  }, [triggerKey]);

  return headingRef;
}
