# ADR-017 — Arquitetura frontend por *features*, TanStack Query e Service Worker `NetworkOnly`

- **Status:** Aceito (Fase 5)
- **Contexto:** O proprietário está aprendendo JS/TS/React; misturar Redux/Zustand, pastas espalhadas por tipo e cache agressivo de Service Worker aumentaria a complexidade e o risco de vazar dados sensíveis em dispositivos compartilhados ou exibir estados desatualizados (violando as Regras 2 e 9).
- **Alternativas avaliadas:**
  1. Pastas por tipo (`components/`, `pages/`) + Redux + cache *stale-while-revalidate* em rotas da API.
  2. **Arquitetura orientada a *features*** (`app/shared/features/{auth,pair,home,reunion,history,privacy}`), **TanStack Query** (sem Redux/Zustand, zero UI otimista crítica), **`apiClient` único** (`X-CSRF-Token`, `Idempotency-Key`, timeout `45 s`) e **Service Worker `NetworkOnly` em TODO `/api/v1/*`**.
- **Decisão:** Adotar pastas por *feature* com regra de dependência imposta via ESLint `no-restricted-imports`, tipos gerados por **`openapi-typescript`**, *code splitting* (`import()` *lazy* do leitor QR `qr-scanner` ≤ 100 KB gzip), **Service Worker `NetworkOnly` em TODO `/api/v1/*`** (mais `/healthz` e `/readyz`) e **purga completa no logout/exclusão (`PURGE_USER_CACHE`)**.
- **Consequências:**
  - Zero *drift* entre backend e frontend (`tsc --noEmit`), bundle inicial enxuto (Home ≤ 150 KB gzip) e zero risco de cachear tokens, QR Codes, códigos curtos ou respostas privadas.
  - Leitura *offline* usa apenas snapshot mínimo não sensível gerenciado pelo app com aviso claro de somente leitura.
