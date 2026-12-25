# ADR-011 — Deploy em Container único (mesma origem)

- **Status:** Aceito (Fase 3; detalhado na Fase 5)
- **Contexto:** Servir PWA (React/Vite) e API (FastAPI) em domínios distintos exige configuração complexa de CORS, `SameSite=None` e sofre restrições do ITP no Safari/iOS. Além disso, gerenciar dois deploys gratuitos aumenta a complexidade operacional.
- **Alternativas avaliadas:**
  1. **Opção 1 — Container único (Docker multi-stage):** FastAPI serve `/api/v1/*`, `/healthz`, `/readyz` e os estáticos `dist/` do Vite sob a **mesma origem real**.
  2. **Opção 2 — CDN gratuita (Pages/Vercel) + Proxy Reverso `/api/*` → FastAPI:** estáticos não sofrem *cold start*, mas exige regras proprietárias de *rewrite* e cuidado extra com cookies/cache.
- **Decisão:** Adotar a **Opção 1 (Container único)** no MVP, com usuário **não-root** e sem Node/npm na imagem final. Em desenvolvimento local, o **proxy nativo do Vite** encaminha `/api`, `/healthz` e `/readyz` para `localhost:8000`. O fallback SPA **nunca** captura `/api/*` inexistente (devolve **HTTP `404` JSON `NOT_FOUND`**).
- **Consequências:**
  - Cookie `HttpOnly; Secure; SameSite=Lax` funciona nativamente em iOS e Android sem CORS complexo.
  - Apenas 1 serviço PaaS gratuito para manter, com zero *vendor lock-in* (evolução para Opção 2 continua viável no futuro sem mudar regras de negócio).
