# ADR-016 — Interface desacoplada de evidência de presença (`PresenceEvidenceVerifier`)

- **Status:** Aceito (Fase 5)
- **Contexto:** Conforme `ADR-002`, o MVP usa **QR dinâmico + código curto digitável**, mas a v2 poderá adicionar **Bluetooth BLE nativo** via Capacitor. Acoplar a lógica de QR/código diretamente no `ReunionService` obrigaria reescrever a máquina de estados no futuro.
- **Alternativas avaliadas:**
  1. Implementar `if evidence_type == "qr" ... elif evidence_type == "code" ...` diretamente dentro de `ReunionService`.
  2. **Padrão *Strategy / Protocol* (`PresenceEvidenceVerifier`)** com implementações isoladas registradas em mapa (`QrTokenVerifier` e `ShortCodeVerifier`).
- **Decisão:** Isolar a validação de cada tipo de evidência atrás do contrato **`PresenceEvidenceVerifier`**, que recebe a sessão bloqueada (`FOR UPDATE`), payload e `server_now_utc`, devolvendo resultado tipado (`VALID`, `INVALID`, `EXPIRED`, `ALREADY_USED` + indicador de contabilização em `failed_attempts`).
- **Consequências:**
  - Adicionar `BleHandshakeVerifier` na v2 exige apenas criar uma nova implementação e registrá-la — **zero reescrita** de `ReunionService`, `reunions` ou idempotência.
  - Testabilidade simplificada via verificadores *stub* em testes unitários (`ARQ-10`).
