/**
 * Shim local para `qr-scanner-worker.min.js`.
 * Evita `URL.createObjectURL(new Blob(...))` e preserva `worker-src 'self'`
 * estrito sem `blob:` na CSP de produção.
 */
export function createWorker(): Worker {
  return new Worker('/qr-scanner-worker.js');
}
