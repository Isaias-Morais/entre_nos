/**
 * Registra o Service Worker externo (`/sw.js`) exclusivamente em produção,
 * evitando qualquer `<script>` inline no `index.html` (`script-src 'self'`).
 */
export function registerServiceWorker(): void {
  if (!import.meta.env.PROD) return;
  if (typeof window === 'undefined' || !('serviceWorker' in navigator)) return;

  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(() => {
      // Falha silenciosa em ambientes sem suporte ou bloqueados pelo navegador.
    });
  });
}
