# ADR-005 — Resolução R6 × R10 — Alternativa D (LGPD)

- **Status:** Aceito (Fase 1; detalhado na Fase 4)
- **Contexto:** Existe tensão direta entre a **Regra 6** (preservar histórico de encontros) e a **Regra 10 / LGPD Art. 18** (direito individual de eliminação de dados pessoais). Como o histórico é compartilhado por dois titulares, apagar tudo unilateralmente destrói a memória do outro, enquanto manter dados pessoais bloqueia o direito legal de quem saiu.
- **Alternativas avaliadas:**
  1. **A — Exclusão unilateral completa (*hard delete*):** viola Regra 6 para quem fica.
  2. **B — Exclusão mútua obrigatória:** viola LGPD (risco legal).
  3. **C — Arquivamento (*soft delete*):** mantém PII retida; não cumpre eliminação definitiva.
  4. **D — Exportação JSON prévia + anonimização irreversível na saída unilateral + *hard delete* quando ambos excluem** (separando *Encerrar vínculo* de *Excluir conta*).
- **Decisão:** Adotar a **Alternativa D**. *Encerrar vínculo* mantém contas ativas e move o histórico para *"Vínculos anteriores"* (somente leitura). *Excluir conta* exige senha atual, oferece exportação JSON prévia e executa: (a) **saída unilateral:** `DELETE` físico em `users`, `user_sessions`, `idempotency_keys` e `invites`, `user_id = NULL` (`ANONYMIZED`) em `pair_members` e preservação apenas de marcos sem PII em `reunions` (*"Parceiro anterior"*); (b) **saída bilateral:** *hard delete* físico em cascata de `pairs` e todo o histórico.
- **Consequências:**
  - Cumpre anonimização real (Art. 12 LGPD — sem tabela reversível) e preserva marcos de datas para quem permanece.
  - Backups criptografados retêm cópias antigas por até **14 dias** antes da sobrescrita natural (informado com transparência no Aviso de Privacidade).
