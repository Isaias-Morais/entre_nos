# ADR-001 — Estrutura de documentação por domínio

- **Status:** Aceito (Fase 1; materializado antes da Fase 8 em `entre_nos/`)
- **Contexto:** O projeto **Entre Nós** envolve múltiplos domínios (Produto, Arquitetura, Design, Segurança, Testes e ADRs) e também tem objetivo didático de portfólio em Engenharia de Software. Uma pasta `docs/` plana ficaria poluída conforme as fases avançassem.
- **Alternativas avaliadas:**
  1. Arquivos planos na raiz de `docs/` (ex.: `docs/PRODUCT_VISION.md`).
  2. Subpastas por domínio (`docs/product/`, `docs/architecture/`, `docs/design/`, `docs/security/`, `docs/testing/`) + `docs/DECISIONS/` + `docs/CHANGELOG.md`.
- **Decisão:** Adotar a organização em **subpastas por domínio** com `docs/DECISIONS/` para ADRs e `docs/CHANGELOG.md` na raiz de `docs/`. A materialização física ocorre no diretório oficial `entre_nos/`.
- **Consequências:**
  - Navegação previsível e escalável para todas as fases do ciclo de vida.
  - Exige manter os links relativos atualizados em `README.md` e `docs/DECISIONS/README.md`.
