import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { gzipSync } from 'node:zlib';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, '..');
const distDir = path.join(repoRoot, 'frontend', 'dist');
const assetsDir = path.join(distDir, 'assets');

const LIMITS = {
  homeTotalGzip: 150 * 1024,
  mainJsGzip: 120 * 1024,
  cssGzip: 25 * 1024,
  reunionChunkGzip: 15 * 1024,
  scannerTotalGzip: 100 * 1024,
};

function formatKiB(bytes) {
  return `${(bytes / 1024).toFixed(2)} KiB (${bytes} B)`;
}

function measureFile(filePath) {
  const buf = readFileSync(filePath);
  return {
    raw: buf.length,
    gzip: gzipSync(buf).length,
    text: buf.toString('utf8'),
  };
}

function fail(message, failures) {
  failures.push(message);
}

const failures = [];

if (!existsSync(distDir) || !existsSync(assetsDir)) {
  console.error(`ERRO: diretório de build não encontrado: ${distDir}`);
  process.exit(1);
}

const indexHtmlPath = path.join(distDir, 'index.html');
const themeInitPath = path.join(distDir, 'theme-init.js');
const workerPath = path.join(distDir, 'qr-scanner-worker.js');

const indexHtml = measureFile(indexHtmlPath);
const themeInit = existsSync(themeInitPath)
  ? measureFile(themeInitPath)
  : { raw: 0, gzip: 0, text: '' };
const assetNames = readdirSync(assetsDir).sort();

const mainJsName = assetNames.find(
  (name) => name.startsWith('index-') && name.endsWith('.js'),
);
const mainCssName = assetNames.find(
  (name) => name.startsWith('index-') && name.endsWith('.css'),
);
const reunionJsName = assetNames.find(
  (name) => name.startsWith('reunion-') && name.endsWith('.js'),
);
const scannerJsName = assetNames.find(
  (name) => name.startsWith('qr-scanner') && name.endsWith('.js'),
);
const scannerShimName = assetNames.find(
  (name) => name.startsWith('qrScannerWorkerShim-') && name.endsWith('.js'),
);

if (!mainJsName) fail('Chunk principal index-*.js não encontrado.', failures);
if (!mainCssName) fail('Bundle CSS principal index-*.css não encontrado.', failures);
if (!reunionJsName) fail('Chunk lazy reunion-*.js não encontrado.', failures);
if (!scannerJsName) fail('Chunk lazy qr-scanner*.js não encontrado.', failures);
if (!existsSync(workerPath)) {
  fail('Worker estático dist/qr-scanner-worker.js não encontrado.', failures);
}

const mainJs = mainJsName ? measureFile(path.join(assetsDir, mainJsName)) : null;
const mainCss = mainCssName ? measureFile(path.join(assetsDir, mainCssName)) : null;
const reunionJs = reunionJsName
  ? measureFile(path.join(assetsDir, reunionJsName))
  : null;
const scannerJs = scannerJsName
  ? measureFile(path.join(assetsDir, scannerJsName))
  : null;
const scannerShim = scannerShimName
  ? measureFile(path.join(assetsDir, scannerShimName))
  : { raw: 0, gzip: 0, text: '' };
const worker = existsSync(workerPath) ? measureFile(workerPath) : null;

const homeTotalGzip =
  indexHtml.gzip +
  themeInit.gzip +
  (mainJs?.gzip ?? 0) +
  (mainCss?.gzip ?? 0);

const scannerTotalGzip =
  (scannerJs?.gzip ?? 0) + scannerShim.gzip + (worker?.gzip ?? 0);

console.log('=== Bundle Budget & CSP Check (frontend/dist) ===');
console.log(`index.html:            ${formatKiB(indexHtml.gzip)} gzip`);
console.log(`theme-init.js:         ${formatKiB(themeInit.gzip)} gzip`);
if (mainJs) {
  console.log(`${mainJsName}:  ${formatKiB(mainJs.gzip)} gzip (limite <= 120 KiB)`);
}
if (mainCss) {
  console.log(`${mainCssName}: ${formatKiB(mainCss.gzip)} gzip (limite <= 25 KiB)`);
}
console.log(
  `HOME TOTAL:            ${formatKiB(homeTotalGzip)} gzip (limite <= 150 KiB)`,
);
if (reunionJs) {
  console.log(
    `${reunionJsName}:    ${formatKiB(reunionJs.gzip)} gzip (limite <= 15 KiB)`,
  );
}
if (scannerJs) {
  console.log(`${scannerJsName}: ${formatKiB(scannerJs.gzip)} gzip`);
}
if (scannerShimName) {
  console.log(`${scannerShimName}: ${formatKiB(scannerShim.gzip)} gzip`);
}
if (worker) {
  console.log(`qr-scanner-worker.js:  ${formatKiB(worker.gzip)} gzip`);
}
console.log(
  `SCANNER LAZY TOTAL:    ${formatKiB(scannerTotalGzip)} gzip (limite <= 100 KiB)`,
);

if (mainJs && mainJs.gzip > LIMITS.mainJsGzip) {
  fail(
    `main JS acima do limite: ${formatKiB(mainJs.gzip)} > ${formatKiB(LIMITS.mainJsGzip)}`,
    failures,
  );
}
if (mainCss && mainCss.gzip > LIMITS.cssGzip) {
  fail(
    `CSS acima do limite: ${formatKiB(mainCss.gzip)} > ${formatKiB(LIMITS.cssGzip)}`,
    failures,
  );
}
if (homeTotalGzip > LIMITS.homeTotalGzip) {
  fail(
    `Home total acima do limite: ${formatKiB(homeTotalGzip)} > ${formatKiB(LIMITS.homeTotalGzip)}`,
    failures,
  );
}
if (reunionJs && reunionJs.gzip > LIMITS.reunionChunkGzip) {
  fail(
    `Chunk /reencontro acima do limite: ${formatKiB(reunionJs.gzip)} > ${formatKiB(LIMITS.reunionChunkGzip)}`,
    failures,
  );
}
if (scannerTotalGzip > LIMITS.scannerTotalGzip) {
  fail(
    `Scanner lazy total acima do limite: ${formatKiB(scannerTotalGzip)} > ${formatKiB(LIMITS.scannerTotalGzip)}`,
    failures,
  );
}

/* CSP checks: zero <script> ou <style> inline em dist/index.html */
const inlineScripts = [
  ...indexHtml.text.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi),
].filter(
  (match) =>
    !/\bsrc\s*=/i.test(match[1] ?? '') || (match[2] ?? '').trim().length > 0,
);
if (inlineScripts.length > 0) {
  fail(`dist/index.html contém ${inlineScripts.length} <script> inline.`, failures);
}
if (/<style\b/i.test(indexHtml.text)) {
  fail('dist/index.html contém <style> inline.', failures);
}

/* CSP checks: zero blob worker em dist/assets/ ou dist/qr-scanner-worker.js */
const blobWorkerPatterns = [
  /createObjectURL\s*\(\s*new\s+Blob\b/,
  /new\s+Worker\s*\(\s*URL\.createObjectURL\b/,
];

const filesToScan = [
  ...assetNames.map((name) => path.join(assetsDir, name)),
  ...(existsSync(workerPath) ? [workerPath] : []),
];

for (const filePath of filesToScan) {
  const rel = path.relative(repoRoot, filePath);
  const content = readFileSync(filePath, 'utf8');
  for (const pattern of blobWorkerPatterns) {
    if (pattern.test(content)) {
      fail(`Blob worker detectado em ${rel} (${pattern}).`, failures);
    }
  }
}

if (failures.length > 0) {
  console.error('\nFALHA NA VERIFICAÇÃO DE ORÇAMENTO/CSP:');
  for (const item of failures) {
    console.error(`- ${item}`);
  }
  process.exit(1);
}

console.log('\nOK: todos os orçamentos gzip e invariantes CSP foram atendidos.');
