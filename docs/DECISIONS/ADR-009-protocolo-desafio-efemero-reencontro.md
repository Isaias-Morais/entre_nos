# ADR-009 — Protocolo de desafio efêmero de reencontro (QR 20 s + código 3 min)

- **Status:** Aceito (Fases 1–3; refinado nas Fases 4 e 6)
- **Contexto:** Para cumprir as **Regras 1, 4, 5, 7 e 8** em PWA pura (Android e iOS), o desafio precisa impedir auto-confirmação, *replay attack* e força bruta, sem frustrar um casal real em aeroporto/café com 4G instável.
- **Alternativas avaliadas:**
  1. Apenas um botão simples (facilmente forjável).
  2. TTL muito curto único (ex.: 30 s também para digitar código — alta frustração) ou TTL longo demais (facilita envio de print remoto).
  3. **Dois relógios distintos:** rotação rápida do **QR Code dinâmico (20 s + 5 s *grace* invisível)** apenas para o token imediatamente anterior da mesma sessão ativa, e **sessão/código curto digitável de 3 min (8 chars sem ambíguos, ~40 bits, bloqueio após 5 erros persistido no PostgreSQL)**.
- **Decisão:** Adotar o protocolo de dois relógios, armazenando apenas **`HMAC-SHA256`** do QR e do código curto no banco. O código curto permanece **apenas em memória** no iniciador (em caso de reload `F5`, o QR continua ativo via servidor e o código não é reexibido por segurança).
- **Consequências:**
  - Excelente equilíbrio entre segurança contra *replay*/força bruta e usabilidade real (fallback imediato se câmera falhar ou for negada).
  - Timer visual mostra **somente os 20 s** (*grace* de 5 s permanece invisível para absorver latência móvel).
