# ADR-004 — Pós-reencontro imediato (*Reencontro hoje!*) e estado vazio inicial

- **Status:** Aceito (Fase 1)
- **Contexto:** Duas lacunas de produto precisavam de definição clara para o MVP: (1) o que ocorre imediatamente após confirmar um reencontro; (2) o que exibir para uma dupla recém-criada sem nenhum encontro confirmado.
- **Alternativas avaliadas:**
  1. Estado separado *"Juntos agora"* (exige regra de saída unilateral/mútua e timeout caso esqueçam de encerrar) vs. início imediato de *"0 dias desde o último encontro"* com badge *"Reencontro hoje!"* por 24 h UTC.
  2. Permitir informar data histórica inicial manual (não verificada) vs. estado vazio acolhedor *"Aguardando o 1º reencontro"*.
- **Decisão:** Ao confirmar um reencontro, o contador passa imediatamente a **"0 dias desde o último encontro"** com badge **"Reencontro hoje!"** nas primeiras **24 h UTC** (sem estado separado *"Juntos agora"*). Antes do 1º reencontro, exibir apenas **"Aguardando o 1º reencontro"** (sem data declarada manual).
- **Consequências:**
  - Máquina de estados mais simples, sem risco de casais ficarem "presos" em estado *"Juntos agora"*.
  - Histórico contém exclusivamente encontros verificados mutuamente (aderência estrita às Regras 5 e 6).
