import { readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  ERROR_CODE_MESSAGES,
  NETWORK_ERROR_MESSAGE,
  OFFLINE_ERROR_MESSAGE,
  TIMEOUT_ERROR_MESSAGE,
} from '@/shared/api/errorMessages';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');
const srcRoot = path.join(frontendRoot, 'src');

function readFrontend(relPath: string): string {
  return readFileSync(path.join(frontendRoot, relPath), 'utf-8');
}

function collectSourceFiles(dir: string): string[] {
  const results: string[] = [];
  for (const entry of readdirSync(dir)) {
    const fullPath = path.join(dir, entry);
    const stats = statSync(fullPath);
    if (stats.isDirectory()) {
      results.push(...collectSourceFiles(fullPath));
    } else if (/\.(ts|tsx)$/.test(entry)) {
      results.push(fullPath);
    }
  }
  return results;
}

describe('A11y & Microcopy Audit (MVP-19)', () => {
  it('index.html possui lang pt-BR, viewport-fit=cover, title neutro, zero inline e zero CDN', () => {
    const html = readFrontend('index.html');
    expect(html).toMatch(/<html[^>]*\blang="pt-BR"/i);
    expect(html).toMatch(/viewport-fit=cover/i);
    expect(html).toMatch(/<title>Entre Nós<\/title>/);
    const inlineScripts = [
      ...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi),
    ].filter(
      (m) => !/\bsrc\s*=/i.test(m[1] ?? '') || (m[2] ?? '').trim().length > 0,
    );
    expect(inlineScripts).toHaveLength(0);
    expect(html).not.toMatch(/<style\b/i);
    expect(html).not.toMatch(/https?:\/\//i);
  });

  it('ThemeSelector implementa radiogroup acessível com 3 opções, min-h-11 e gap-2', () => {
    const src = readFrontend('src/shared/theme/ThemeSelector.tsx');
    expect(src).toContain('role="radiogroup"');
    expect(src).toContain('role="radio"');
    expect(src).toContain('aria-checked={isSelected}');
    expect(src).toContain('grid-cols-3 gap-2');
    expect(src).toContain('min-h-11');
    expect(src).toContain("'Sistema'");
    expect(src).toContain("'Claro'");
    expect(src).toContain("'Escuro'");
    expect(src).toContain('Salvo apenas neste aparelho.');
  });

  it('LiveRegionProvider expõe regiões aria-live polite e assertive', () => {
    const src = readFrontend('src/shared/a11y/LiveRegionProvider.tsx');
    expect(src).toContain('aria-live="polite"');
    expect(src).toContain('aria-live="assertive"');
    expect(src).toContain('role="status"');
    expect(src).toContain('role="alert"');
  });

  it('modais implementam role="dialog", aria-modal="true" e suporte à tecla Escape', () => {
    const dialogs = [
      'src/shared/ui/ConfirmDialog2Step.tsx',
      'src/features/home/EditMeetingModal.tsx',
      'src/features/reunion/QrScannerSheet.tsx',
    ];
    for (const relPath of dialogs) {
      const src = readFrontend(relPath);
      expect(src, `${relPath} deve ter role="dialog"`).toContain('role="dialog"');
      expect(src, `${relPath} deve ter aria-modal="true"`).toContain('aria-modal="true"');
      expect(src, `${relPath} deve fechar com Escape`).toMatch(/['"]Escape['"]/);
    }
  });

  it('componentes com animações/transições respeitam prefers-reduced-motion e contadores usam tabular-nums', () => {
    const motionFiles = [
      'src/shared/ui/StatusBanner.tsx',
      'src/shared/ui/PrimaryButton.tsx',
      'src/shared/ui/SecondaryButton.tsx',
      'src/shared/ui/FormField.tsx',
      'src/shared/theme/ThemeSelector.tsx',
      'src/features/reunion/QrPresenterCard.tsx',
    ];
    for (const relPath of motionFiles) {
      const src = readFrontend(relPath);
      expect(src, `${relPath} deve respeitar motion-reduce:`).toMatch(/motion-reduce:/);
    }

    const tabularFiles = [
      'src/features/home/CountdownHero.tsx',
      'src/features/reunion/QrPresenterCard.tsx',
      'src/features/reunion/ReunionPage.tsx',
    ];
    for (const relPath of tabularFiles) {
      const src = readFrontend(relPath);
      expect(src, `${relPath} deve usar tabular-nums`).toContain('tabular-nums');
    }
  });

  it('AuthPage não tem checkbox pré-marcado e formulários têm autocomplete adequado', () => {
    const authSrc = readFrontend('src/features/auth/AuthPage.tsx');
    expect(authSrc).not.toMatch(/\bdefaultChecked\b/);
    expect(authSrc).not.toMatch(/checked\s*=\s*\{\s*true\s*\}/);
    expect(authSrc).toMatch(/useState\(false\)/);
    expect(authSrc).toMatch(/autoComplete="name"/);
    expect(authSrc).toMatch(/current-password/);
    expect(authSrc).toMatch(/new-password/);

    const dialogSrc = readFrontend('src/shared/ui/ConfirmDialog2Step.tsx');
    expect(dialogSrc).toContain('autoComplete="current-password"');

    const shortCodeSrc = readFrontend('src/features/reunion/ShortCodeInput.tsx');
    expect(shortCodeSrc).toContain('autoComplete="off"');
    expect(shortCodeSrc).toContain('autoCorrect="off"');
    expect(shortCodeSrc).toContain('autoCapitalize="characters"');
    expect(shortCodeSrc).toContain('spellCheck={false}');
  });

  it('errorMessages e JSX de páginas não expõem jargões técnicos (traceback, SQL, HTTP 500, exception, stack trace)', () => {
    const forbidden = /\b(traceback|sql|http\s*500|exception|stack\s*trace)\b/i;

    const allErrorTexts = [
      ...Object.values(ERROR_CODE_MESSAGES),
      NETWORK_ERROR_MESSAGE,
      TIMEOUT_ERROR_MESSAGE,
      OFFLINE_ERROR_MESSAGE,
    ];
    for (const text of allErrorTexts) {
      expect(text).not.toMatch(forbidden);
    }

    const pageFiles = collectSourceFiles(path.join(srcRoot, 'features')).filter(
      (file) => file.endsWith('.tsx'),
    );
    const violations: string[] = [];
    for (const file of pageFiles) {
      const rel = path.relative(frontendRoot, file);
      const raw = readFileSync(file, 'utf-8');
      const withoutComments = raw
        .replace(/\/\*[\s\S]*?\*\//g, '')
        .replace(/^\s*\/\/.*$/gm, '');
      // Checa apenas literais/texto visível (fora de identificadores TypeScript)
      if (/\b(traceback|stack\s*trace|http\s*500|sqlite|psycopg)\b/i.test(withoutComments)) {
        violations.push(rel);
      }
      if (/>\s*[^<{]*\b(sql|exception)\b[^<{]*</i.test(withoutComments)) {
        violations.push(rel);
      }
    }
    expect(violations).toEqual([]);
  });
});
