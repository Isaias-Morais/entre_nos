# ADR-012 — Rotinas agendadas gratuitas no GitHub Actions e PaaS agnóstico

- **Status:** Aceito (Fase 3)
- **Contexto:** Planos gratuitos de PaaS frequentemente não incluem *cron jobs* nativos nem backups automáticos de longa duração. Ao mesmo tempo, o projeto precisa cumprir teto **R$ 0,00/mês**, `RPO ≤ 24 h / RTO ≤ 2 h` e retenções LGPD (`Idempotency-Key` 48 h, sessões 7 d pós-expiração, convites/sessões encerrados 30 d, backups 14 d).
- **Alternativas avaliadas:**
  1. Serviços pagos de backup/scheduler ou SDK proprietário de nuvem.
  2. **Workflows agendados gratuitos no GitHub Actions** (`backup-pg.yml` + `cleanup-db.yml`) operando sobre PostgreSQL padrão e **escolha do provedor PaaS/PG adiada para a Fase 16**.
- **Decisão:** Adotar **GitHub Actions agendado** para `pg_dump` diário criptografado (retenção **14 dias**) e limpeza em lotes (`48 h / 7 d / 30 d`), mantendo a infraestrutura **agnóstica de provedor** (projetada para o menor denominador comum: 256–512 MB RAM, ≤ 10 conexões, 1 instância).
- **Consequências:**
  - Zero *vendor lock-in* e portabilidade total via Docker Compose / `pg_dump` / `psql`.
  - Exige alerta manual/mensal de cotas gratuitas (70% atenção / 80% ação obrigatória) e *restore drill* obrigatório antes da publicação.
