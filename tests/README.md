# Suíte de Testes (E2E e Performance)

Este diretório centraliza os testes de ponta a ponta e de carga previstos para a **Fase 13**. Os testes unitários e de integração do backend permanecem em `backend/tests/`.

## Estrutura prevista

- `tests/e2e/`: testes end-to-end de fluxos críticos do usuário com **Playwright** (ex.: autenticação, pareamento, registro de encontros e privacidade/LGPD).
- `tests/perf/`: testes de carga, latência e concorrência (incluindo teto de pool do banco e `MAX_HASH_CONCURRENCY`) com **k6** ou **Locust**.

> Antes de executar testes contra ambientes compartilhados, confirme o uso exclusivo de bancos efêmeros e dados sintéticos (sem PII real).
