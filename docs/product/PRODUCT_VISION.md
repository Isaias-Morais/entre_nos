# Visão do Produto — Entre Nós

> **Fase de origem:** Fase 1 — *Product Discovery* (consolidada com as decisões aprovadas nas Fases 1 a 7, até `2026-12-24`).
> **Status:** Aprovado para o início da implementação (Fase 8 — Preparação do Ambiente).
> **Nota didática:** Na Engenharia de Produto, o *Product Discovery* existe para reduzir o risco de construir a coisa errada. Este documento registra **por que** o **Entre Nós** existe, **para quem** ele é feito, o que entra e o que fica fora do **MVP** (*Produto Mínimo Viável*), e como cada objetivo respeita as **10 Regras Invioláveis**.

---

## 1. Problema Identificado e Dores Atuais

Pessoas que vivem separadas pela distância (casais, amigos próximos ou familiares) enfrentam dores recorrentes ao usar aplicativos comuns de contagem regressiva:

- **Contadores solitários e desconectados:** apps genéricos ficam isolados em um único celular, gerando divergência de datas, fusos horários e expectativas entre as duas pessoas.
- **Perda do significado do reencontro:** encerrar a contagem é um clique unilateral (ou automático quando a data chega), mesmo quando um voo atrasa ou o encontro é adiado.
- **Falta de memória histórica confiável:** após o encontro, o contador é sobrescrito ou apagado, perdendo o registro de quantas vezes se viram e há quanto tempo não se encontram.
- **Desconfiança de estado e sincronização:** falhas de rede ou alterações manuais de horário no aparelho geram contagens diferentes entre os dois lados.

---

## 2. Público-Alvo e Cenários de Uso

| Segmento / Persona | Cenário principal | Necessidade central |
| :--- | :--- | :--- |
| **Casais em relacionamento à distância *(foco primário do MVP)*** | Moram em cidades/estados diferentes e se veem em intervalos semanais ou mensais. | Compartilhar a espera, celebrar o reencontro real (confirmado pelos dois) e preservar a linha do tempo do relacionamento. |
| **Amigos próximos ou familiares em cidades diferentes *(secundário)*** | Encontros esporádicos (férias, feriados, visitas familiares). | Alinhar a próxima data e manter registro afetivo dos reencontros sem depender de grupos ou redes sociais. |

- **Decisão de foco:** a linguagem e os cenários do MVP priorizam **casais à distância**, mas a modelagem e a arquitetura permanecem agnósticas para atender amigos e familiares no futuro.
- **Não-público no MVP:** grupos com 3 ou mais pessoas, eventos corporativos ou comunidades públicas. A identidade central do produto é a exclusividade bilateral (**exatamente 2 pessoas**).

---

## 3. Proposta de Valor e Diferencial

> **Proposta de valor:** *"O único espaço privado para duas pessoas acompanharem juntas a espera pelo próximo encontro — e registrarem cada reencontro apenas quando ambos realmente estiverem juntos."*

### Diferenciais frente a apps comuns de contagem regressiva
1. **Vínculo exclusivo bilateral (1:1):** um único espaço compartilhado e privado entre duas contas individuais.
2. **Reencontro compartilhado com confirmação mútua e proximidade validada (R1, R4, R5, R7):** a contagem de distância só é encerrada com participação ativa das duas contas distintas e validação no servidor — nunca por botão unilateral nem aproximação não validada.
3. **Fonte única de verdade temporal (R2, R3):** o servidor (`NOW()` UTC do PostgreSQL) define contadores e expirações, eliminando divergências entre aparelhos.
4. **Memória preservada (R6):** cada reencontro confirmado vira registro histórico *append-only* (somente acréscimo), em vez de desaparecer.
5. **Privacidade por design e custo zero (R10):** sem rastreadores/analytics, sem indicador de *"último acesso"*, sem geolocalização no MVP e com controle transparente dos dados (Alternativa D — LGPD).

---

## 4. Escopo do MVP vs. Não-Escopo

> **Nota didática:** *MVP (Produto Mínimo Viável)* é a menor versão que entrega valor real, valida o diferencial central do produto e cabe no ritmo de aprendizado técnico do proprietário (base em Python/FastAPI/SQLAlchemy/PostgreSQL/Git, evoluindo em TypeScript/React/PWA).

### O que ENTRA no MVP
- Cadastro, login e logout individuais com autenticação própria no FastAPI (cookie seguro).
- Pareamento exclusivo de **exatamente 2 contas** via **link de convite longo** (`24 h`, uso único).
- Visualização compartilhada sincronizada entre dispositivos.
- Definição, edição e cancelamento livre da data do próximo encontro (com registro de autoria e controle otimista `version`).
- Contagem regressiva até o próximo encontro (calculada em UTC e exibida no fuso local, com fuso opcional do parceiro).
- Contador de dias desde o último encontro confirmado (ou estado vazio acolhedor *"Aguardando o 1º reencontro"*).
- Confirmação mútua de reencontro em **PWA pura** via **QR Code dinâmico (`20 s` + `5 s` *grace* invisível) + código curto digitável (`8 chars`, `3 min`, bloqueio após `5 erros`)**.
- Histórico imutável (*append-only*) de encontros confirmados + seção ***"Vínculos anteriores"*** (somente leitura).
- Exibição transparente do estado de conexão, sincronização e confirmação (*offline* somente leitura).
- Privacidade e LGPD (**Alternativa D**): consentimentos explícitos, encerrar vínculo, exportar dados em JSON e excluir conta (anonimização unilateral / *hard delete* bilateral).
- **Temas Claro e Escuro (`Sistema / Claro / Escuro`)** — *adendo obrigatório aprovado em `ADR-013`*, com preferência salva apenas no cliente e QR Code fixo em `#000000` / `#FFFFFF` nos dois temas.

### O que FICA FORA do MVP (Não-Escopo)
| Item fora do MVP | Justificativa |
| :--- | :--- |
| **App nativo em lojas (App Store / Google Play) / Capacitor / Bluetooth BLE** | Mantém custo **R$ 0,00/mês** (sem Apple Developer/Play Store/Xcode) e evita restrições do iOS Safari PWA no MVP; interface desacoplada permite evoluir na v2. |
| **Geolocalização (GPS) ou verificação por mapa/raio** | Rejeitada no MVP por privacidade (R10), permissões invasivas e falsificação trivial no cliente. |
| **WebSocket ou SSE** | Substituído por REST + polling curto (`2,5–3 s`) exclusivamente durante sessão aberta; simplifica aprendizado e PaaS gratuito. |
| **Estado separado *"Juntos agora"*** | Substituído por início imediato de *"0 dias desde o último encontro"* + destaque *"Reencontro hoje!"* (`< 24 h` UTC). |
| **Código curto de convite / múltiplos vínculos ativos** | Convite é apenas link longo (segurança); máximo de **1 vínculo ativo** por conta no MVP. |
| **Data histórica inicial manual (pré-app)** | Estado vazio acolhedor evita registros não verificados (R5, R6). |
| **Recuperação automática de senha (*"esqueci minha senha"*)** | Adiada no MVP para manter custo/setup zero sem SMTP pago ou serviço externo. |
| **Web Push avançado e widgets de tela inicial** | Dependências específicas de instalação no iOS/SO; avaliados no pós-MVP. |
| **Chat, fotos, álbum, diário, gamificação, mapas e planos pagos** | Fora do diferencial central; aumenta custo de armazenamento, moderação e prazo. |
| **Analytics / rastreadores de terceiros / *"último acesso"*** | Contraria a política de privacidade discreta e minimização de dados (R10). |

---

## 5. Os 11 Objetivos do Produto × As 10 Regras Invioláveis

### As 10 Regras Invioláveis
1. **R1:** Nenhum usuário individual poderá confirmar sozinho um reencontro.
2. **R2:** O backend será a autoridade sobre o estado dos contadores.
3. **R3:** O horário do dispositivo não poderá ser considerado fonte confiável.
4. **R4:** A confirmação deverá envolver os dois usuários.
5. **R5:** Nenhum reencontro poderá ser registrado apenas por uma aproximação não validada.
6. **R6:** O histórico deverá preservar os registros anteriores.
7. **R7:** Toda operação crítica deverá ser validada no servidor.
8. **R8:** Falhas de sincronização não poderão gerar registros duplicados.
9. **R9:** A aplicação deverá apresentar claramente o estado de conexão e confirmação.
10. **R10:** A privacidade e o consentimento dos dois usuários deverão ser respeitados.

### Mapeamento dos 11 Objetivos
| # | Objetivo do Produto | Atendimento no MVP | Regras Invioláveis |
| :- | :--- | :--- | :--- |
| **1** | Criar contas individuais | Cadastro, login, logout e edição básica de perfil (`display_name` e `timezone` opcional). | R7, R10 |
| **2** | Conectar exatamente duas contas via convite | Link único (`CSPRNG ≥ 128 bits`, `SHA-256`, `24 h`), prévia de consentimento e aceite atômico em `pair_members`. | R7, R10 |
| **3** | Compartilhar informações entre os dois usuários | Espaço compartilhado privado visível apenas aos membros do vínculo ativo. | R7, R10 |
| **4** | Definir data para o próximo encontro | Criar, editar e cancelar livremente com autoria (`updated_by`) e `version` otimista. | R2, R3, R7 |
| **5** | Visualizar contagem regressiva | Cálculo oficial em UTC (`NOW()` do PostgreSQL) convertido para o fuso local (e fuso opcional do parceiro). | R2, R3, R9 |
| **6** | Visualizar dias desde o último encontro | Contador derivado do último reencontro confirmado (ou estado vazio inicial *"Aguardando o 1º reencontro"*). | R2, R3, R6 |
| **7** | Detectar proximidade quando tecnicamente possível | Handshake físico universal via QR dinâmico (`20 s` + `5 s` *grace* invisível) + código curto (`8 chars`); interface desacoplada para BLE na v2. | R5, R7, R9, R10 |
| **8** | Confirmar reencontro com participação dos dois | Sessão de `3 min`, confirmação por conta distinta (`confirmer_id <> initiator_id`), validação no servidor e limpeza condicional (`≤ 48 h`). | R1, R4, R5, R7, R8, R9 |
| **9** | Registrar todos os encontros no histórico | Linha do tempo cronológica *append-only* (`UNIQUE(reunion_session_id)`) + seção *"Vínculos anteriores"* em leitura. | R6, R8 |
| **10** | Sincronizar dados entre dispositivos | REST + polling curto (`2,5–3 s`) só em sessão aberta + ressincronização em `visibilitychange`/`online`; *offline* somente leitura. | R2, R8, R9 |
| **11** | Proteger dados e privacidade | Consentimentos explícitos, zero analytics/*"último acesso"*, CSP estrita e Alternativa D (Export JSON, encerrar vínculo, exclusão unilateral/bilateral). | R7, R10 |

---

## 6. Decisões Aprovadas de Custo Zero (Fases 1–7)

- **Custo operacional:** teto estrito de **R$ 0,00/mês** (sem cartão obrigatório, sem Redis/SMTP/APM pago e sem taxas de lojas).
- **Plataforma e deploy:** **PWA pura** em **Container único** (*same-origin*: FastAPI serve `dist/` do Vite + `/api/v1/*`), com **PostgreSQL 16** padrão e zero *vendor lock-in*.
- **Autenticação própria:** e-mail + senha (Argon2id `m=19456 KiB, t=2, p=1`), sessão `14 dias` em cookie `HttpOnly; Secure; SameSite=Lax` e CSRF determinístico via HMAC.
- **Conflito R6 × R10:** **Alternativa D** — separar *Encerrar vínculo* (arquiva em *"Vínculos anteriores"*) de *Excluir conta* (export JSON + anonimização irreversível unilateral; *hard delete* total bilateral).
- **Estrutura de documentação:** subpastas por domínio em `docs/` + `docs/DECISIONS/` (ADRs) + `docs/CHANGELOG.md` (materializadas em `c:\Users\isaia\PycharmProjects\entre_nos\`).
- **Atualização obrigatória — Tema Escuro (`ADR-013`):** após a aprovação da Fase 6, o proprietário determinou suporte a **dois temas — Claro e Escuro — além da opção `Sistema`** (`prefers-color-scheme`), salvo apenas localmente em `entre-nos-theme` (sem coluna no PostgreSQL), sem script inline (`public/theme-init.js` externo `'self'`) e mantendo o **QR Code sempre `#000000` sobre `#FFFFFF` puro com *quiet zone* ≥ 16 px** mesmo no tema escuro.

---

## 7. Referências Relacionadas

- [Requisitos Funcionais, Regras de Negócio e RNFs](./REQUIREMENTS.md)
- [User Stories e Critérios de Aceitação](./USER_STORIES.md)
- [Roadmap e Backlog do MVP (Fases 8–16)](./MVP_ROADMAP.md)
- [Índice de Decisões Arquiteturais (ADRs)](../DECISIONS/README.md)
- [Histórico de Mudanças (CHANGELOG)](../CHANGELOG.md)
