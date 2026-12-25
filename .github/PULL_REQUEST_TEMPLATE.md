## Resumo da mudança

<!-- Descreva brevemente o que foi alterado e o motivo. -->

## Referência e tipo

- **Referência:** `MVP-XX` / `RF-XX` / `RNF-XX` *(ex.: `MVP-04`, `RF-25`, `RNF-CON`)*
- **Tipo (*Conventional Commits*):**
  - [ ] `feat` (nova funcionalidade)
  - [ ] `fix` (correção de bug)
  - [ ] `docs` (documentação)
  - [ ] `test` (testes)
  - [ ] `refactor` (refatoração sem mudar comportamento)
  - [ ] `chore` (infra, CI, dependências ou manutenção)

## Checklist oficial (5 itens — `docs/architecture/ARCHITECTURE.md` seção 6)

- [ ] **1.** `RF`/`RNF`/`MVP-XX` e as **10 Regras Invioláveis** atendidas
- [ ] **2.** Testes passando em **PostgreSQL real (`postgres:16-alpine`)** se tocar banco
- [ ] **3.** UI validada em **Claro + Escuro**, **`360 px`** e **`focus-visible`** *(quando aplicável)*
- [ ] **4.** **Zero segredo/token/e-mail** no diff ou logs
- [ ] **5.** **ADR e `CHANGELOG.md`** atualizados *(quando aplicável)*

## Como foi testado

<!-- Liste comandos executados (pytest, ruff, vitest, npm run build, docker compose, etc.) ou indique por que não se aplica. -->
