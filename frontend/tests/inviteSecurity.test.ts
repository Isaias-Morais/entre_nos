import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcRoot = path.resolve(__dirname, '../src');

function readIfExists(relativePath: string): string | null {
  const fullPath = path.join(srcRoot, relativePath);
  if (!existsSync(fullPath)) return null;
  return readFileSync(fullPath, 'utf-8');
}

describe('inviteSecurity', () => {
  it('InvitePage limpa /convite#<token> via history.replaceState e não persiste token em storage', () => {
    const invitePage = readIfExists('features/pair/InvitePage.tsx');
    expect(invitePage).not.toBeNull();
    expect(invitePage!).toContain('replaceState');
    expect(invitePage!).not.toMatch(/localStorage|sessionStorage/);
    expect(invitePage!).not.toMatch(/\/api\/v1\/invites\/preview\?/);
  });

  it('features/pair/api.ts envia token apenas no corpo JSON de preview e accept', () => {
    const pairApi = readIfExists('features/pair/api.ts');
    expect(pairApi).not.toBeNull();
    expect(pairApi!).toContain('/api/v1/invites/preview');
    expect(pairApi!).not.toMatch(/preview\?token=/i);
    expect(pairApi!).not.toMatch(/accept\?token=/i);
    expect(pairApi!).not.toMatch(/localStorage|sessionStorage/);
  });

  it('features/auth não grava token, senha ou e-mail em localStorage/sessionStorage', () => {
    const authApi = readIfExists('features/auth/api.ts');
    const authPage = readIfExists('features/auth/AuthPage.tsx');
    expect(authApi).not.toBeNull();
    expect(authPage).not.toBeNull();
    expect(authApi!).not.toMatch(/localStorage|sessionStorage/);
    expect(authPage!).not.toMatch(/localStorage|sessionStorage/);
    expect(authPage!).toMatch(/autoComplete/i);
  });
});
