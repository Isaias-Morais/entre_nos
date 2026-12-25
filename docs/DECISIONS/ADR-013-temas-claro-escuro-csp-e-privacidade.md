# ADR-013 — Temas Claro e Escuro (`Sistema / Claro / Escuro`), CSP estrita e privacidade discreta

- **Status:** Aceito *(atualizado na aprovação da Fase 6 / entrada da Fase 7, substituindo a restrição anterior de tema único)*
- **Contexto:** O proprietário aprovou a Fase 6 solicitando suporte oficial aos **temas Claro e Escuro (`light` + `dark`)** já no MVP para conforto visual em uso noturno/real, mantendo teto **R$ 0,00/mês**, **CSP estrita (`script-src 'self'; style-src 'self'; media-src 'self' blob:`)**, zero CDN externa e leitura física confiável do QR Code em câmeras Android e iOS.
- **Alternativas avaliadas:**
  1. Apenas tema claro no MVP *(descartada pelo proprietário)*.
  2. Claro + Escuro com biblioteca/CDN de tema ou `<script>` inline em `index.html` *(rejeitada por quebrar CSP estrita e orçamento)*.
  3. **Claro + Escuro via CSS custom properties (`:root` + `@media (prefers-color-scheme: dark)` + `.theme-light`/`.theme-dark`) + seletor acessível `Sistema / Claro / Escuro` + `public/theme-init.js` externo síncrono (`'self'`) + QR fixo `#000000`/`#FFFFFF`**.
- **Decisão:**
  - Suportar **3 opções (`Sistema / Claro / Escuro`)**, respeitando `prefers-color-scheme` por padrão.
  - Salvar apenas a preferência cosmética em `localStorage` sob a chave **`entre-nos-theme`**, validada por ***allowlist* estrita `['system', 'light', 'dark']`** (zero coluna no PostgreSQL; pode ser mantida no logout).
  - Evitar *FOUC* com **`public/theme-init.js` externo síncrono** (`'self'`, zero inline, zero `eval`, zero leitura de cookie/URL/`#token`).
  - **Área do QR Code permanece SEMPRE `#FFFFFF` puro + `#000000` puro com *quiet zone* ≥ 16 px mesmo no tema escuro.**
  - Mantidos: *system font stack* (0 KB / zero CDN externa), zero *"último acesso"*, zero analytics/rastreadores e zero Web Push no MVP.
- **Consequências:**
  - Acréscimo mínimo (~1 KB gzip de CSS), zero impacto no banco de dados e zero custo adicional.
  - Exige **verificação dupla WCAG 2.1 AA (Claro + Escuro)** e teste físico de leitura de QR no escuro nas Fases 10, 14 e 15.
