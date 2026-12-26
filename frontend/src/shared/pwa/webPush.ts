/**
 * Utilitários Web Push (VAPID) do navegador sem dependências externas.
 */

export interface BrowserPushKeys {
  endpoint: string;
  p256dh: string;
  auth: string;
}

export function isWebPushSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof navigator !== 'undefined' &&
    'serviceWorker' in navigator &&
    'PushManager' in window &&
    'Notification' in window
  );
}

export function isIosDevice(): boolean {
  if (typeof navigator === 'undefined') return false;
  const ua = navigator.userAgent || '';
  return /iPad|iPhone|iPod/.test(ua);
}

export function isStandaloneDisplayMode(): boolean {
  if (typeof window === 'undefined') return false;
  const matchMediaStandalone =
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(display-mode: standalone)').matches;
  const navStandalone =
    Boolean(
      (navigator as Navigator & { standalone?: boolean }).standalone,
    );
  return matchMediaStandalone || navStandalone;
}

export function urlBase64ToUint8Array(base64Url: string): Uint8Array {
  const padding = '='.repeat((4 - (base64Url.length % 4)) % 4);
  const base64 = (base64Url + padding).replace(/-/g, '+').replace(/_/g, '/');
  const raw = window.atob(base64);
  const output = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) {
    output[i] = raw.charCodeAt(i);
  }
  return output;
}

function arrayBufferToBase64Url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.byteLength; i += 1) {
    binary += String.fromCharCode(bytes[i] ?? 0);
  }
  return window
    .btoa(binary)
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/g, '');
}

export function extractSubscriptionKeys(
  subscription: PushSubscription,
): BrowserPushKeys | null {
  const p256dhBuffer = subscription.getKey('p256dh');
  const authBuffer = subscription.getKey('auth');
  if (!subscription.endpoint || !p256dhBuffer || !authBuffer) {
    return null;
  }
  return {
    endpoint: subscription.endpoint,
    p256dh: arrayBufferToBase64Url(p256dhBuffer),
    auth: arrayBufferToBase64Url(authBuffer),
  };
}

export async function getCurrentPushSubscription(): Promise<PushSubscription | null> {
  if (!isWebPushSupported()) return null;
  try {
    const registration = await navigator.serviceWorker.ready;
    return await registration.pushManager.getSubscription();
  } catch {
    return null;
  }
}

export async function subscribeBrowserPush(
  vapidPublicKey: string,
): Promise<BrowserPushKeys> {
  if (!isWebPushSupported()) {
    throw new Error('Este navegador não oferece suporte a notificações push.');
  }

  const permission = await Notification.requestPermission();
  if (permission !== 'granted') {
    throw new Error(
      'Permissão de notificação não concedida. Você pode ativar nas configurações do aparelho.',
    );
  }

  const registration = await navigator.serviceWorker.ready;
  let subscription = await registration.pushManager.getSubscription();
  if (!subscription) {
    const appServerKey = urlBase64ToUint8Array(vapidPublicKey);
    subscription = await registration.pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: appServerKey.buffer as ArrayBuffer,
    });
  }

  const keys = extractSubscriptionKeys(subscription);
  if (!keys) {
    throw new Error('Não foi possível obter as chaves de notificação do navegador.');
  }
  return keys;
}

export async function unsubscribeBrowserPush(): Promise<string | null> {
  if (!isWebPushSupported()) return null;
  try {
    const registration = await navigator.serviceWorker.ready;
    const subscription = await registration.pushManager.getSubscription();
    if (!subscription) return null;
    const endpoint = subscription.endpoint;
    await subscription.unsubscribe();
    return endpoint;
  } catch {
    return null;
  }
}
