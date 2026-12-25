import { readdirSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const frontendRoot = path.resolve(__dirname, '..');
const srcRoot = path.join(frontendRoot, 'src');

function collectSourceFiles(dir: string): string[] {
  const results: string[] = [];
  for (const entry of readdirSync(dir)) {
    const fullPath = path.join(dir, entry);
    const stats = statSync(fullPath);
    if (stats.isDirectory()) {
      results.push(...collectSourceFiles(fullPath));
    } else if (/\.(ts|tsx|js|jsx|css)$/.test(entry)) {
      results.push(fullPath);
    }
  }
  return results;
}

function stripComments(source: string): string {
  return source
    .replace(/\/\*[\s\S]*?\*\//g, '')
    .replace(/^\s*\/\/.*$/gm, '');
}

describe('securityHygiene', () => {
  const files = collectSourceFiles(srcRoot);

  it('src/ não contém dangerouslySetInnerHTML, eval, new Function ou style={{ inline', () => {
    const violations: string[] = [];

    for (const file of files) {
      const rel = path.relative(frontendRoot, file);
      const raw = readFileSync(file, 'utf-8');
      const code = stripComments(raw);

      if (code.includes('dangerouslySetInnerHTML')) {
        violations.push(`${rel}: dangerouslySetInnerHTML`);
      }
      if (/\beval\s*\(/.test(code)) {
        violations.push(`${rel}: eval(`);
      }
      if (/\bnew\s+Function\b/.test(code)) {
        violations.push(`${rel}: new Function`);
      }
      if (/style\s*=\s*\{\s*\{/.test(code)) {
        violations.push(`${rel}: style={{ inline`);
      }
      if (/\bDate\.now\s*\(/.test(code)) {
        violations.push(`${rel}: Date.now(`);
      }
    }

    expect(violations).toEqual([]);
  });

  it('src/ não usa localStorage/sessionStorage fora de theme.ts e offlineSnapshot.ts', () => {
    const allowedStorageFiles = new Set([
      path.join('src', 'shared', 'theme', 'theme.ts'),
      path.join('src', 'shared', 'pwa', 'offlineSnapshot.ts'),
    ]);

    const violations: string[] = [];
    for (const file of files) {
      const rel = path.relative(frontendRoot, file);
      if (allowedStorageFiles.has(rel)) continue;
      const code = stripComments(readFileSync(file, 'utf-8'));
      if (/\blocalStorage\b|\bsessionStorage\b/.test(code)) {
        violations.push(rel);
      }
    }

    expect(violations).toEqual([]);
  });

  it('index.html não contém scripts/styles inline nem CDN externa', () => {
    const indexHtml = readFileSync(path.join(frontendRoot, 'index.html'), 'utf-8');
    // Não pode ter <script> com corpo inline (apenas src="...")
    const inlineScripts = [...indexHtml.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)].filter(
      (match) => match[2]?.trim().length > 0 && !/\bsrc\s*=/i.test(match[1] ?? ''),
    );
    expect(inlineScripts).toHaveLength(0);
    expect(indexHtml).not.toMatch(/<style\b/i);
    expect(indexHtml).not.toMatch(/https?:\/\//i);
  });

  it('src/ não referencia CDNs externas (http/https)', () => {
    const violations: string[] = [];
    for (const file of files) {
      const rel = path.relative(frontendRoot, file);
      const code = stripComments(readFileSync(file, 'utf-8'));
      if (/https?:\/\/(?!127\.0\.0\.1|localhost)/i.test(code)) {
        violations.push(rel);
      }
    }
    expect(violations).toEqual([]);
  });
});
