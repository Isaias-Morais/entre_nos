import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');
const cssPath = path.join(repoRoot, 'frontend', 'src', 'index.css');
const themeInitPath = path.join(repoRoot, 'frontend', 'public', 'theme-init.js');
const indexHtmlPath = path.join(repoRoot, 'frontend', 'index.html');

function extractDeclarations(blockBody) {
  const tokens = {};
  const regex = /(--[a-z0-9-]+)\s*:\s*([^;]+);/gi;
  let match;
  while ((match = regex.exec(blockBody)) !== null) {
    tokens[match[1].trim()] = match[2].trim().toLowerCase();
  }
  return tokens;
}

function extractRuleBlock(source, selectorRegex) {
  const match = selectorRegex.exec(source);
  if (!match) {
    throw new Error(`Bloco CSS não encontrado para: ${selectorRegex}`);
  }
  const openBrace = source.indexOf('{', match.index);
  let depth = 0;
  for (let i = openBrace; i < source.length; i += 1) {
    if (source[i] === '{') depth += 1;
    else if (source[i] === '}') {
      depth -= 1;
      if (depth === 0) {
        return source.slice(openBrace + 1, i);
      }
    }
  }
  throw new Error(`Chave não fechada no bloco CSS: ${selectorRegex}`);
}

function parseHexColor(hex) {
  const normalized = hex.trim().toLowerCase();
  const match = /^#([0-9a-f]{6})$/.exec(normalized);
  if (!match) {
    throw new Error(`Cor hex inválida para cálculo WCAG: "${hex}"`);
  }
  const value = match[1];
  return [
    parseInt(value.slice(0, 2), 16) / 255,
    parseInt(value.slice(2, 4), 16) / 255,
    parseInt(value.slice(4, 6), 16) / 255,
  ];
}

function linearizeChannel(c) {
  return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

function relativeLuminance(hex) {
  const [r, g, b] = parseHexColor(hex).map(linearizeChannel);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(hexA, hexB) {
  const l1 = relativeLuminance(hexA);
  const l2 = relativeLuminance(hexB);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

const PAIRS = [
  ['--text-primary', '--bg-app', 4.5, 'Texto'],
  ['--text-primary', '--bg-surface', 4.5, 'Texto'],
  ['--text-secondary', '--bg-app', 4.5, 'Texto'],
  ['--text-secondary', '--bg-surface', 4.5, 'Texto'],
  ['--accent-primary', '--bg-app', 4.5, 'Texto'],
  ['--accent-primary', '--bg-surface', 4.5, 'Texto'],
  ['--on-accent', '--accent-primary', 4.5, 'Texto'],
  ['--on-accent', '--accent-primary-hover', 4.5, 'Texto'],
  ['--badge-today-text', '--badge-today-bg', 4.5, 'Texto'],
  ['--success-text', '--success-bg', 4.5, 'Texto'],
  ['--warning-text', '--warning-bg', 4.5, 'Texto'],
  ['--danger-text', '--danger-bg', 4.5, 'Texto'],
  ['--on-danger-solid', '--danger-solid', 4.5, 'Texto'],
  ['--info-text', '--info-bg', 4.5, 'Texto'],
  ['--offline-text', '--offline-bg', 4.5, 'Texto'],
  ['--border-input', '--bg-app', 3.0, 'UI'],
  ['--border-input', '--bg-surface', 3.0, 'UI'],
  ['--focus-ring', '--bg-app', 3.0, 'UI'],
  ['--focus-ring', '--bg-surface', 3.0, 'UI'],
  ['--qr-fg', '--qr-bg', 21.0, 'QR'],
];

const cssSource = readFileSync(cssPath, 'utf8');
const themeInitSource = readFileSync(themeInitPath, 'utf8');
const indexHtmlSource = readFileSync(indexHtmlPath, 'utf8');

const rootLight = extractDeclarations(extractRuleBlock(cssSource, /(?:^|\n):root\s*\{/));
const mediaDarkOuter = extractRuleBlock(cssSource, /@media\s*\(prefers-color-scheme:\s*dark\)\s*\{/);
const mediaDark = extractDeclarations(extractRuleBlock(mediaDarkOuter, /:root:not\(\.theme-light\)\s*\{/));
const classLight = extractDeclarations(extractRuleBlock(cssSource, /:root\.theme-light\s*\{/));
const classDark = extractDeclarations(extractRuleBlock(cssSource, /:root\.theme-dark\s*\{/));

const failures = [];

function compareTokenBlocks(nameA, blockA, nameB, blockB) {
  const keys = new Set([...Object.keys(blockA), ...Object.keys(blockB)]);
  for (const key of keys) {
    if (blockA[key] !== blockB[key]) {
      failures.push(`Drift entre ${nameA} e ${nameB} no token ${key}: ${blockA[key]} vs ${blockB[key]}`);
    }
  }
}

compareTokenBlocks(':root', rootLight, ':root.theme-light', classLight);
compareTokenBlocks('@media dark', mediaDark, ':root.theme-dark', classDark);

function auditTheme(label, tokens) {
  console.log(`\n=== Auditoria WCAG 2.1 AA — Tema ${label} ===`);
  console.log(
    `${'Par (fg / bg)'.padEnd(46)} ${'Cores'.padEnd(20)} ${'Tipo'.padEnd(6)} ${'Razão'.padEnd(9)} ${'Piso'.padEnd(8)} Status`,
  );
  console.log('-'.repeat(104));

  for (const [fgKey, bgKey, minRatio, kind] of PAIRS) {
    const fgHex = tokens[fgKey];
    const bgHex = tokens[bgKey];
    if (!fgHex || !bgHex) {
      failures.push(`Token ausente no tema ${label}: ${fgKey} ou ${bgKey}`);
      continue;
    }
    const ratio = contrastRatio(fgHex, bgHex);
    const passed = ratio >= minRatio - 0.001;
    const tier =
      kind === 'QR'
        ? passed
          ? 'OK (21:1)'
          : 'FAIL'
        : kind === 'UI'
          ? passed
            ? 'AA UI'
            : 'FAIL'
          : ratio >= 7.0
            ? 'AAA'
            : passed
              ? 'AA'
              : 'FAIL';

    console.log(
      `${`${fgKey} / ${bgKey}`.padEnd(46)} ${`${fgHex} / ${bgHex}`.padEnd(20)} ${kind.padEnd(6)} ${`${ratio.toFixed(2)}:1`.padEnd(9)} ${`>= ${minRatio.toFixed(1)}`.padEnd(8)} ${tier}`,
    );

    if (!passed) {
      failures.push(
        `[${label}] ${fgKey} (${fgHex}) em ${bgKey} (${bgHex}) = ${ratio.toFixed(2)}:1 < ${minRatio.toFixed(1)}:1`,
      );
    }
  }
}

auditTheme('Claro (:root / .theme-light)', rootLight);
auditTheme('Escuro (@media / .theme-dark)', classDark);

console.log('\n=== Sincronia de theme-color (theme-init.js & index.html) ===');
const expectedLightBg = rootLight['--bg-app'];
const expectedDarkBg = classDark['--bg-app'];
if (!themeInitSource.toLowerCase().includes(expectedLightBg)) {
  failures.push(`public/theme-init.js não contém cor clara ${expectedLightBg}`);
}
if (!themeInitSource.toLowerCase().includes(expectedDarkBg)) {
  failures.push(`public/theme-init.js não contém cor escura ${expectedDarkBg}`);
}
if (!indexHtmlSource.toLowerCase().includes(`content="${expectedLightBg}"`)) {
  failures.push(`index.html meta[name="theme-color"] não está sincronizado com ${expectedLightBg}`);
}
console.log(
  `theme-init.js: light=${expectedLightBg} dark=${expectedDarkBg} | index.html meta=${expectedLightBg}`,
);

if (failures.length > 0) {
  console.error('\nFALHAS ENCONTRADAS NA AUDITORIA WCAG:');
  for (const item of failures) {
    console.error(`- ${item}`);
  }
  process.exit(1);
}

console.log('\nOK: 4 blocos CSS sincronizados, theme-init.js/index.html alinhados e 100% dos pares WCAG 2.1 AA aprovados.');
