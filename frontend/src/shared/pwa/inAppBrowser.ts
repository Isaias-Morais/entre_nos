export type InAppBrowserName =
  | 'WhatsApp'
  | 'Instagram'
  | 'Facebook'
  | 'TikTok'
  | 'Line'
  | null;

const IN_APP_PATTERNS: ReadonlyArray<{ name: Exclude<InAppBrowserName, null>; pattern: RegExp }> = [
  { name: 'WhatsApp', pattern: /WhatsApp/i },
  { name: 'Instagram', pattern: /Instagram/i },
  { name: 'Facebook', pattern: /FBAN|FBAV/i },
  { name: 'TikTok', pattern: /TikTok|BytedanceWebview|musical_ly/i },
  { name: 'Line', pattern: /\bLine\//i },
];

export function detectInAppBrowser(userAgent?: string): InAppBrowserName {
  const ua =
    userAgent ??
    (typeof navigator !== 'undefined' ? navigator.userAgent : '');
  if (!ua) return null;

  for (const entry of IN_APP_PATTERNS) {
    if (entry.pattern.test(ua)) {
      return entry.name;
    }
  }
  return null;
}

export function isInAppBrowser(userAgent?: string): boolean {
  return detectInAppBrowser(userAgent) !== null;
}
