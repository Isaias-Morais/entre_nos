---
name: Relato de segurança
about: Orientação para relato responsável de vulnerabilidades (sem expor segredos ou dados reais).
title: "security: "
labels: ["security"]
---

## ⚠️ NÃO publique segredos ou vulnerabilidades exploráveis nesta issue

Antes de enviar qualquer informação, siga estas regras obrigatórias:

- **NUNCA anexe ou cole** senhas, `SECRET_KEY`, cookies de sessão, `X-CSRF-Token`, links `/convite#<token>` válidos, códigos curtos ativos, chaves privadas, dumps de banco ou e-mails reais.
- Se a vulnerabilidade permitir acesso indevido, bypass de autenticação/CSRF, exposição de PII ou quebra das 10 Regras Invioláveis, **prefira relato privado** (ex.: aba *Security → Report a vulnerability* do GitHub, quando habilitada no repositório) antes de abrir uma issue pública.
- Para alertas genéricos de dependência ou hardening sem risco de exploração imediata, descreva apenas o **tipo do problema**, o **pacote/versão** ou **arquivo/módulo afetado** e a **mitigação sugerida**.

## Informações seguras para triagem

- **Área afetada:** (ex.: `backend/app/core`, `frontend/public/theme-init.js`, `.github/workflows/ci.yml`, dependência `X`)
- **Impacto potencial:** (ex.: exposição de dado, bypass de regra, CVE High/Critical)
- **Referência (`RFS`/`RNFS`/`CAS`):** (se aplicável, consulte `docs/security/SECURITY.md`)
- **Como validar a correção (sem dados reais):**
