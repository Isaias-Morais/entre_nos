# Design System — Entre Nós

> **Status:** Oficial (Pré-Desenvolvimento aprovado — Fases 6 e 7, `ADR-013` atualizado)  
> **Escopo:** Tema **Claro** e Tema **Escuro** (`Sistema / Claro / Escuro`), *mobile-first*, **WCAG 2.1 AA** (maioria dos pares em **AAA**), **R$ 0,00/mês**, zero CDN externa, compatível com **CSP estrita (`script-src 'self'; style-src 'self'; media-src 'self' blob:`)**.  
> **Documentos relacionados:** [WIREFRAMES_AND_FLOWS.md](./WIREFRAMES_AND_FLOWS.md) · [ARCHITECTURE.md](../architecture/ARCHITECTURE.md) · [SECURITY.md](../security/SECURITY.md) · [TEST_PLAN.md](../testing/TEST_PLAN.md)

---

## 1. Direção Visual

A identidade visual do **Entre Nós** é **editorial, calma, acolhedora e direta** — desenhada para duas pessoas que desejam acompanhar a espera pelo próximo encontro sem ruído visual nem ansiedade:

- **Tema Claro (`light`):** inspirado em papel quente suave (`#FAF8F5`), cards brancos limpos (`#FFFFFF`) e acento vinho-rosé discreto (`#9B3447`).
- **Tema Escuro (`dark`):** carvão quente suave (`#141615`, evitando preto puro que cansa em telas OLED), superfícies elevadas (`#1F2220`) e acento rosé luminoso (`#E58093`) com texto escuro nos botões sólidos — conforto visual noturno com contraste AA/AAA.
- **Hierarquia:** emoção e contadores no centro, **estado de conexão sempre visível no topo (Regra 9)** e ação primária na zona do polegar (terço inferior).
- **Sobriedade:** sem sombras pesadas, sem gradientes estridentes, sem avatares/fotos/animações excessivas.

---

## 2. Paleta Oficial — Claro e Escuro (WCAG 2.1 AA/AAA Verificado)

> **Nota didática:** a razão de contraste WCAG 2.1 é calculada pela fórmula oficial de luminância relativa `(L1 + 0,05) / (L2 + 0,05)`. O piso mínimo **AA** exige **≥ 4,5:1** para texto normal e **≥ 3,0:1** para texto grande, ícones essenciais, bordas de controle e anel de foco. Todos os pares abaixo foram verificados matematicamente e **devem ser reconfirmados automaticamente via `axe-core`** nas Fases 10 e 14.

Todos os **19 tokens originais** do tema claro são espelhados 1-para-1 no tema escuro, somados a **2 tokens semânticos de texto sobre botão sólido** (`--on-accent` e `--on-danger-solid`), permitindo que os componentes troquem de tema **100% via CSS** — sem `if` em React.

| Token CSS | Claro (`light`) | Escuro (`dark`) | Uso | Contraste Claro | Contraste Escuro | Status |
| :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| `--bg-app` | `#FAF8F5` | `#141615` | Fundo principal da página | Base | Base | — |
| `--bg-surface` | `#FFFFFF` | `#1F2220` | Cards, modais, inputs | Base | Base | — |
| `--border-subtle` | `#E5DFD6` | `#343836` | Divisórias **apenas decorativas** (não usar p/ delimitar input sozinho) | Decorativo | Decorativo | N/A |
| `--border-input` | `#766F66` | `#8A8D88` | Borda de inputs, botões secundários e controles | **4,68:1** (`bg`) / **4,96:1** (`surface`) | **5,40:1** (`bg`) / **4,77:1** (`surface`) | AA ≥ 3:1 (UI) ✓ |
| `--text-primary` | `#1F2421` | `#F3EFEA` | Títulos, contadores, corpo principal | **14,89:1** (`bg`) / **15,77:1** (`surface`) | **15,88:1** (`bg`) / **14,03:1** (`surface`) | AAA ✓ |
| `--text-secondary` | `#525855` | `#B8B3AC` | Rótulos auxiliares, datas, metadados | **6,87:1** (`bg`) / **7,28:1** (`surface`) | **8,73:1** (`bg`) / **7,71:1** (`surface`) | AAA ✓ |
| `--accent-primary` | `#9B3447` | `#E58093` | Botão primário, links e destaques ativos | **6,66:1** (texto em `bg`) / **7,06:1** (com branco) | **6,79:1** (texto em `bg`) / **6,00:1** (em `surface`) | AA/AAA ✓ |
| `--on-accent` | `#FFFFFF` | `#1D0E12` | Texto/ícone sobre `--accent-primary` | **7,06:1** | **6,99:1** | AA/AAA ✓ |
| `--accent-primary-hover` | `#7E2637` | `#F09EAE` | Estado hover/pressed do botão primário | **9,46:1** (com `--on-accent`) | **9,10:1** (com `--on-accent`) | AAA ✓ |
| `--badge-today-bg` | `#FCECEF` | `#3D1C24` | Fundo do badge *"Reencontro hoje!"* (`< 24 h` UTC) | — | — | — |
| `--badge-today-text` | `#7E2637` | `#FBCAD4` | Texto do badge *"Reencontro hoje!"* | **8,28:1** | **10,44:1** | AAA ✓ |
| `--focus-ring` | `#235789` | `#7CB4E8` | Contorno `focus-visible` (`2 px`, offset `2 px`) | **7,09:1** (`bg`) / **7,51:1** (`surface`) | **8,27:1** (`bg`) / **7,30:1** (`surface`) | AA ≥ 3:1 (UI) ✓ |
| `--success-bg` | `#E8F5EE` | `#153323` | Fundo: confirmado, sincronizado, vínculo criado | — | — | — |
| `--success-text` | `#195836` | `#9AE0B7` | Texto/ícone de sucesso | **7,51:1** | **8,96:1** | AAA ✓ |
| `--warning-bg` | `#FFF3DB` | `#38270A` | Fundo: data ultrapassada, QR rotacionou, *cold start* | — | — | — |
| `--warning-text` | `#6E4100` | `#F7CF86` | Texto/ícone de atenção | **7,89:1** | **9,73:1** | AAA ✓ |
| `--danger-bg` | `#FDECEE` | `#3F161D` | Fundo: erro, sessão expirada, alerta de exclusão | — | — | — |
| `--danger-text` | `#8B1B2B` | `#FFB8C2` | Texto/ícone de erro ou perigo | **8,04:1** | **9,60:1** | AAA ✓ |
| `--danger-solid` | `#9E1F30` | `#F07484` | Fundo de botão destrutivo final (excluir conta) | — | — | — |
| `--on-danger-solid` | `#FFFFFF` | `#24080D` | Texto sobre `--danger-solid` | **7,80:1** | **6,77:1** | AA/AAA ✓ |
| `--info-bg` | `#E7F1F8` | `#142A3B` | Fundo: aguardando parceiro, *in-app browser*, dica iOS | — | — | — |
| `--info-text` | `#1A4A68` | `#A6D4F5` | Texto/ícone informativo | **8,24:1** | **9,36:1** | AAA ✓ |
| `--offline-bg` | `#ECEEF0` | `#2B2E31` | Fundo: faixa *offline* somente leitura | — | — | — |
| `--offline-text` | `#3C4146` | `#D6D9DD` | Texto/ícone *offline* | **8,87:1** | **9,65:1** | AAA ✓ |
| `--qr-fg` / `--qr-bg` | **`#000000` / `#FFFFFF`** | **`#000000` / `#FFFFFF`** | **QR Code dinâmico — SEMPRE FIXO nos 2 temas** | **21,00:1** | **21,00:1** | Máximo ✓ |

> **Regra obrigatória para QR Code no Tema Escuro:** o cartão do QR permanece **sempre `#FFFFFF` puro com módulos `#000000` puros e *quiet zone* branca mínima de `≥ 16 px` (`4` módulos)**, garantindo leitura rápida em câmeras Android e iOS mesmo em ambientes escuros. No tema escuro, aplicar uma borda externa discreta (ex.: `1–2 px` `#4A4E4C`) para destacar o cartão branco sobre a superfície `#1F2220` sem interferir na *quiet zone*.

---

## 3. Tipografia Nativa (0 KB / Zero CDN Externa)

Não carregamos fontes externas (Google Fonts ou CDNs) para manter **zero vazamento de IP a terceiros**, **0 KB de fonte no bundle** e o melhor LCP possível:

- **Família principal (`font-sans`):** `system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif`
- **Família de código (`font-mono`):** `ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` — **exclusiva para o código curto `XXXX-XXXX`**, maximizando a distinção visual dos caracteres (alfabeto sem `0/O/1/I/l`).

| Papel | Tamanho | Peso | Altura de linha | Observações |
| :--- | :---: | :---: | :---: | :--- |
| **Hero do contador** (`dias` / contagem) | `40–48 px` (`2.5–3rem`) | `700` | `1.05` | **`tabular-nums`** obrigatório *(dígitos de mesma largura — evita o número "dançar" a cada segundo!)* |
| **Título de tela (`h1`)** | `22–24 px` | `650–700` | `1.25` | Recebe foco programático em troca de rota SPA |
| **Título de card (`h2`)** | `17–18 px` | `600` | `1.3` | — |
| **Corpo padrão** | `16 px` (`1rem`) | `400` | `1.5` | Mínimo `16 px` em `<input>` evita zoom automático no iOS Safari |
| **Auxiliar / rótulo de status** | `14 px` (`0.875rem`) | `500` | `1.4` | — |
| **Selo / badge curto** | `12 px` (`0.75rem`) | `600` | `1.2` | Piso absoluto de texto visível no app |

---

## 4. Tokens de Layout, Espaçamento e Ergonomia Tailwind

- **Escala de espaçamento (base `4 px`):** `4 / 8 / 12 / 16 / 20 / 24 / 32 px`.
  - Padding horizontal padrão de tela: `16 px` (`px-4`).
  - Espaçamento mínimo entre alvos clicáveis vizinhos: **`≥ 8 px` (`gap-2`)**.
  - Espaço entre blocos principais: `16–20 px` (`space-y-4` / `space-y-5`).
- **Raios de borda:**
  - Cards principais e modais: `rounded-2xl` (`16 px`).
  - Botões e inputs: `rounded-xl` (`12 px`).
  - Badges, chips e selos: `rounded-full`.
- **Elevação discreta:** borda fina `1 px` (`--border-subtle`) + sombra muito suave no tema claro (`0 1px 2px rgba(31, 36, 33, 0.05)`); no tema escuro, hierarquia construída pela diferença de luminância entre `#141615` e `#1F2220`.
- **Mobile-first e *Safe Areas*:**
  - Alvos interativos: **`min-h-11 min-w-11` (`≥ 44×44 px`)**; `PrimaryButton` com altura preferencial `≥ 48 px`.
  - Altura mínima de tela: **`min-h-dvh`** (evita corte pela barra retrátil do Safari/Chrome).
  - Margens seguras: **`env(safe-area-inset-top)`** e **`env(safe-area-inset-bottom)`** com `viewport-fit=cover`.
  - Desktop e tablet: coluna central **`max-w-[480px] mx-auto`** (conforto visual e foco afetivo sem esticar contadores pela largura inteira).
- **Conforto sensorial:** aplicar `motion-reduce:transition-none motion-reduce:animate-none` em toda transição, carregamento e celebração.
- **Compatibilidade CSP (`style-src 'self'`):** **100% classes Tailwind estáticas**; proibido injetar `<style>` em runtime ou atualizar `style={{ width: ... }}` dinâmico (o timer visual do QR usa `<progress max="20" />`, SVG `stroke-dashoffset` ou CSSOM via `ref`).

---

## 5. Seletor de Tema (`Sistema / Claro / Escuro`) e Estratégia Zero FOUC / CSP-Safe

### 5.1 Experiência e Acessibilidade do Seletor
- **Localização no MVP:** dentro de **`/privacidade`**, logo abaixo de *"Meu perfil"*, em cartão simples **"Aparência"** (mantém a Home serena e livre de poluição em `360 px`).
- **Controle acessível:** `role="radiogroup"` com **3 botões segmentados** (`grid-cols-3 gap-2`, cada um `min-h-11 ≥ 44 px`):
  - **`Sistema`** *(padrão inicial)* — segue automaticamente o tema do celular (`prefers-color-scheme`).
  - **`Claro`** — fixa paleta clara.
  - **`Escuro`** — fixa paleta escura.
- Cada opção combina **ícone SVG simples + rótulo textual explícito**, `aria-checked`, anel `--focus-ring` e navegação por setas.
- Texto auxiliar honesto: *"Salvo apenas neste aparelho."* (**zero coluna no banco PostgreSQL**).

### 5.2 Arquitetura CSS e CSP Estrita (`script-src 'self'`)
- **Camadas CSS (`~1 KB gzip` extra — folga ampla dentro de `CSS ≤ 25 KB gzip`):**
  1. `:root` define todos os tokens do **tema claro** (padrão seguro).
  2. `@media (prefers-color-scheme: dark)` aplica os tokens do **tema escuro** em `:root:not(.theme-light)` (funciona automaticamente mesmo antes do JS!).
  3. `.theme-light` e `.theme-dark` no `<html>` aplicam o override manual escolhido pelo usuário.
- **Preferência no cliente (`localStorage`):**
  - Chave oficial única: **`entre-nos-theme`**.
  - Validação obrigatória por ***allowlist* estrita `['system', 'light', 'dark']`** dentro de `try/catch` (valor ausente, corrompido ou storage bloqueado → fallback silencioso para `'system'`).
  - Dado puramente cosmético (zero PII, zero segredo, zero token): **pode ser mantida no logout** (enquanto `queryClient`, `csrfToken`, `shortCode`, snapshot *offline* e caches do SW são obrigatoriamente limpos).
- **Barra do navegador / PWA:** atualizar dinamicamente `<meta name="theme-color">` para **`#FAF8F5`** (claro) ou **`#141615`** (escuro).
- **Prevenção de *FOUC* sem script inline (`public/theme-init.js`):**
  - *Nota didática:* **FOUC** (*Flash of Wrong Theme*) é aquele piscar rápido quando a pessoa escolhe `Escuro` manualmente (com o SO em `Claro`) e recarrega a página. Como scripts inline violam `script-src 'self'`, usamos um arquivo **externo síncrono minúsculo** `public/theme-init.js` (`< 300 bytes`), servido da própria origem (`'self'`), com `Cache-Control: no-cache` e incluído no *precache* do SW.
  - Ele **apenas** lê `entre-nos-theme` com `try/catch`, valida a *allowlist*, aplica `.theme-light`/`.theme-dark` no `<html>` e ajusta `theme-color` antes da primeira pintura. **Não** lê cookies, URL, `#token` nem qualquer dado sensível.

---

## 6. Catálogo dos 13 Componentes Reutilizáveis

| Componente | Propósito | Estados Obrigatórios | Notas A11y / CLS |
| :--- | :--- | :--- | :--- |
| `AppShell` | Estrutura base (`safe-area`, `max-w-[480px]`, topo discreto, barra inferior simples) | Padrão, focado (reencontro), somente leitura | `<main>`, foco programático no `<h1>` em troca de rota |
| `StatusBanner` | Faixa fixa de conexão/sincronização (Regra 9) | `online` (discreta), `syncing`, `offline` (persistente + timestamp), `info`, `warning` | Altura mínima reservada (`min-h-[40px]`, evita CLS); ícone + texto + `aria-live` |
| `CountdownHero` | Bloco protagonista da contagem regressiva / próxima data | `future`, `overdue`, `no-date`, `loading` (skeleton) | `tabular-nums` + `min-h` reservado (`CLS ≤ 0,1`) |
| `ReunionBadge24h` | Selo afetivo *"Reencontro hoje!"* (`< 24 h` UTC) | Visível (`reunion_today=true`), oculto | Ícone + texto explícito (não depende só de cor) |
| `PrimaryButton` | Ação principal (`min-h-12`, mínimo absoluto `min-h-11`) | `default`, `hover`, `focus-visible`, `loading` (*"Enviando…"*), `disabled` | Usa `--accent-primary`/`--on-accent`; trava anti-clique duplo em `≤ 100 ms`; rótulo claro se *offline* |
| `FormField` | Label + input (`16 px`) + ajuda + erro | `default`, `focus`, `error`, `disabled`, toggle mostrar senha | `aria-invalid`, `aria-describedby`, `autocomplete` adequado |
| `QrPresenterCard` | QR puro (`#000`/`#FFF`, *quiet zone*), barra **20 s** e `XXXX-XXXX` | `active`, `refreshing`, `reload-warning` (pós-`F5`), `expired` | **Não** expõe os 5 s de *grace*; `aspect-square` fixo; timer via `<progress>`/SVG/CSSOM |
| `QrScannerSheet` | Explicação *just-in-time* da câmera + viewport do scanner *lazy* | `permission-explain`, `scanning`, `qr-rotated`, `denied-fallback` | `<video playsInline muted autoPlay>`; foco preso no modal; `Esc` fecha; botão fechar ≥ `44 px` |
| `ShortCodeInput` | Campo para **8 caracteres (`XXXX-XXXX`)** sem ambíguos | `empty`, `typing` (auto-formata), `invalid` (*tentativas restantes*), `locked` (5 erros) | `font-mono`, `autocomplete="off"`, `autocorrect="off"`, `spellcheck={false}`, `autocapitalize="characters"` |
| `ConfirmDialog2Step` | Diálogo seguro para ações críticas (Encerrar vínculo / Excluir conta) | `summary`, `confirm-input` (senha atual), `submitting`, `error` | Botão **Cancelar/Voltar** com peso visual claro (sem *dark patterns*); `aria-modal` |
| `EmptyState` | Estados vazios acolhedores (1º uso, sem vínculo, sem encontros passados) | `no-history`, `no-pair`, `empty-previous` | Ícone SVG simples + frase afetuosa + CTA opcional |
| `InAppBrowserNotice` | Aviso leve para WhatsApp, Instagram, Facebook, TikTok | Visível (com **Copiar link** preservando `#<token>`), dispensado | Não bloqueia conteúdo; heurística local sem rastreadores |
| `ColdStartNotice` | Aviso calmo quando a API demora **`> 3 s`** (sleep do free tier) | Oculto (`≤ 3 s`), visível (*"Acordando o servidor…"*) | Espaço reservado / overlay sutil; `aria-live="polite"` |

---

## 7. Bibliotecas Enxutas Recomendadas e Orçamento Gzip

> **Meta global (4G móvel):** Rota Home **`≤ 150 KB gzip`** (JS inicial `≤ 120 KB`, CSS `≤ 25 KB`), gerador QR **`≤ 15 KB gzip`**, scanner *lazy* **`≤ 100 KB gzip`**. Confirmar os números reais no build via `rollup-plugin-visualizer` (Fases 10 e 14).

| Função | Biblioteca | Estimativa Gzip | Justificativa / CSP |
| :--- | :--- | :---: | :--- |
| **UI Core** | `react` + `react-dom` | ~45 KB | Stack aprovada |
| **Roteamento** | `react-router` *(imports mínimos)* | ~15–20 KB | Padrão didático e maduro |
| **Estado servidor / polling** | `@tanstack/react-query` | ~12–14 KB | Substitui Redux/Zustand; polling condicionado e *backoff* |
| **Ícones** | `lucide-react` *(tree-shaking nomeado)* | ~2–4 KB | SVGs inline CSP-safe (proibido importar pacote inteiro ou CDN) |
| **Estilos** | Tailwind CSS *(build estático)* | ~6–11 KB | Compila só classes usadas (`style-src 'self'`); inclui tokens Claro + Escuro (~1 KB extra) |
| **Tipos da API** | `openapi-typescript` *(devDependency)* | **0 KB** runtime | Contratos tipados gerados do OpenAPI do FastAPI |
| **Gerador de QR** | `qrcode` (`toCanvas`/`toDataURL`) ou `uqr` | ~2–10 KB | Zero `<style>` inline; `#000000`/`#FFFFFF` em `<canvas>` ou SVG |
| **Scanner QR (*lazy*)** | `qr-scanner` (Nimiq) via `import()` | ~35–45 KB *(com worker)* | Worker *self-hosted* (`worker-src 'self'`), funciona no iOS Safari sem `BarcodeDetector` |
| **UI kits pesados / `html5-qrcode`** | *Descartados* | — | Estouram orçamento ou injetam `style` inline incompatível com CSP estrita |

**Total estimado da Home:** **~85–105 KB gzip** (folga confortável de ~45–65 KB abaixo do teto de `150 KB`).

---

## 8. Prevenção de CLS (`≤ 0,1`) nos Componentes Dinâmicos

> **Nota didática:** *CLS (Cumulative Layout Shift)* mede quanto os elementos "pulam de lugar" durante o carregamento. A regra de ouro é **reservar altura/proporção antes do dado chegar**.

- **`StatusBanner` e `ColdStartNotice`:** reservar faixa/slot estável ou usar overlay discreto não obstrutivo — nunca empurrar o botão **Confirmar reencontro** para baixo sob o dedo da pessoa.
- **`CountdownHero`:** altura mínima fixa (`min-h`) + skeleton do mesmo tamanho enquanto carrega + **`tabular-nums`** para nenhum segundo causar deslocamento lateral.
- **Banner de sessão aberta na Home:** renderizado em espaço reservado ou transição limpa no topo do card principal logo no primeiro frame da resposta da Home.
- **`QrPresenterCard`:** contêiner **`aspect-square`** fixo com *quiet zone* pré-alocada (`p-4 bg-[#FFFFFF]`), evitando pulo quando o QR gera ou rotaciona a cada `20 s`.
- **`ShortCodeInput`:** altura fixa para a linha de erro/tentativas restantes (`min-h-[20px]`), evitando que o botão **Confirmar** salte a cada tentativa inválida.

---

## 9. Ordem Recomendada de Implementação (Fases 10–12)

| Fase | Ordem de Construção | Checkpoint Obrigatório (Claro + Escuro) |
| :--- | :--- | :--- |
| **Fase 10** *(Frontend base)* | 1. Tokens CSS (`:root`, `@media (prefers-color-scheme: dark)`, `.theme-light`/`.theme-dark`) + `shared/theme` + `public/theme-init.js`.<br>2. Primitivos `shared/ui` + `shared/a11y` (`LiveRegionProvider`).<br>3. Features: `auth` → `pair` → `home` → `history` → `privacy` (**incluindo seletor de tema**). | `axe-core` com **0 erros *critical/serious*** em **Claro e Escuro**; inspeção `320/360/430 px`, zoom **200%**, daltonismo, foco `Tab` e `prefers-reduced-motion`. |
| **Fase 11** *(Integração)* | 4. `apiClient` (OpenAPI → TS), `useServerClock`, TanStack Query, SW `NetworkOnly`, CSP estrita e estados reais (`401`, `409`, `429`, `503`, `offline`). | **0 violações CSP** (confirmando `theme-init.js` e ausência de `style` inline); `theme-color` dinâmico; ausência de *FOUC*; CSS `≤ 25 KB` e Home `≤ 150 KB` gzip. |
| **Fase 12** *(Proximidade)* | 5. `QrPresenterCard` (barra `20 s` + `5 s` *grace* invisível + aviso `F5`) → `QrScannerSheet` (*lazy*, `playsInline`) → `ShortCodeInput` (`5` erros) → polling `2,5–3 s` → celebração regra **48 h**. | **Teste físico do QR nos 2 temas** (especialmente **Tema Escuro em quarto escuro e sob luz ambiente**, brilhos 25%/50%/100%, ângulo e reflexo); aviso pós-`F5` e cancelamento em 1 toque. |
