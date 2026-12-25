# ADR-010 — Próxima data (`planned_meetings`), `version` otimista e regra das 48 h

- **Status:** Aceito (Fases 2–4)
- **Contexto:** Qualquer um dos dois parceiros pode criar, editar ou cancelar a data planejada do próximo encontro (`RN-04`). Sem cuidado, duas edições simultâneas sobrescreveriam uma à outra silenciosamente. Além disso, confirmar um reencontro surpresa semanas antes de uma viagem já marcada não deveria apagar essa viagem futura.
- **Alternativas avaliadas:**
  1. Colunas em `pairs` com política *last-write-wins*.
  2. Tabela separada **`planned_meetings` (`1:0..1`, PK = `pair_id`)** com **`version` otimista** (incrementada inclusive ao limpar a data) e **regra de limpeza das 48 h**.
- **Decisão:** Adotar **`planned_meetings`** separada com `version >= 1`, `updated_by_user_id` (`ON DELETE SET NULL`) e `timezone_iana`. Ao confirmar um reencontro (`BOTH_CONFIRMED`): se `scheduled_for` estiver **≤ 48 h** no futuro ou já tiver passado, gravar `origin_type = 'PLANNED'` (com snapshot) e limpar `scheduled_for = NULL` (`version += 1`); se for **> 48 h** no futuro (ou inexistente), gravar `origin_type = 'SURPRISE'` e **preservar** a viagem futura intacta.
- **Consequências:**
  - Edições simultâneas retornam `409 MEETING_VERSION_CONFLICT` para reconciliação consciente na UI.
  - Histórico passado mantém fielmente o selo *Planejado* ou *Surpresa* mesmo após alterações futuras.
