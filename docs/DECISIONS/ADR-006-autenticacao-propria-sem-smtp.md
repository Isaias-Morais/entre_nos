# ADR-006 — Autenticação própria FastAPI sem SMTP no MVP

- **Status:** Aceito (Fases 1–3)
- **Contexto:** O MVP precisa de contas individuais seguras com custo **R$ 0,00/mês**, além de oferecer aprendizado prático em Python/FastAPI para o proprietário. Serviços gerenciados de auth ou SMTP transacional adicionam dependência externa, configuração ou custo.
- **Alternativas avaliadas:**
  1. Provedor de autenticação gerenciado (ex.: Auth0/Supabase Auth).
  2. Autenticação própria no FastAPI com sessão opaca server-side (`SHA-256`) em cookie `HttpOnly; Secure; SameSite=Lax`, **Argon2id** calibrado para free tier (`m=19456 KiB, t=2, p=1`, senha 10–128 chars), semáforo de concorrência (2 em 256 MB / 3 em 512 MB) e **CSRF derivado via HMAC-SHA256**, **adiando *"esqueci minha senha"*** no MVP.
- **Decisão:** Adotar **autenticação própria no FastAPI**, com sessão de **14 dias** revogável no banco, proteção CSRF multi-aba/pós-`F5` via `HMAC-SHA256(SECRET_KEY, "csrf:v1:" + session_id)` e **recuperação de senha por e-mail adiada para o pós-MVP**.
- **Consequências:**
  - Zero dependência de SMTP/SDK externo, custo zero e alto aprendizado em segurança HTTP.
  - As telas de cadastro e login **devem** informar com transparência que não há redefinição automática por e-mail nesta versão e configurar `autocomplete` para gerenciadores de senha.
