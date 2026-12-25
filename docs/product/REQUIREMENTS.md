# Requisitos do Sistema — Entre Nós

> **Fases de origem:** Fase 2 (*Levantamento de Requisitos Funcionais*) e Fase 3 (*Requisitos Não Funcionais*), atualizados com o adendo de **Temas Claro e Escuro** da Fase 7 (`ADR-013`).
> **Nota didática:**
> - **RF (Requisito Funcional):** diz **o que** o sistema faz.
> - **RN (Regra de Negócio):** fixa a **regra** que não muda independente da tela.
> - **RNF (Requisito Não Funcional):** define **qualidades mensuráveis** (desempenho, custo, segurança, acessibilidade, governança). Um bom RNF evita palavras vagas como *"rápido"* ou *"barato"* e traz sempre um **número ou critério binário verificável**.

---

## 1. Parâmetros Oficiais Aprovados (Fonte Única)

| Parâmetro | Valor oficial |
| :--- | :--- |
| **Orçamento mensal do MVP** | **R$ 0,00/mês** (alertas de cota gratuita em **70%** atenção e **80%** ação) |
| **Relógio oficial** | **`NOW()` UTC do PostgreSQL** (`TIMESTAMPTZ`) |
| **Convite de dupla** | Exclusivamente link longo `/convite#<token>` (`CSPRNG ≥ 128 bits`, hash `SHA-256`, **`24 h`**, uso único) |
| **QR dinâmico** | Rotação a cada **`20 s`** (+ **`5 s`** de *grace window* **invisível** no timer visual), `HMAC-SHA256`, **`#000000` / `#FFFFFF` fixo** com *quiet zone* ≥ `16 px` nos 2 temas |
| **Sessão de reencontro & Código curto** | TTL **`3 min`**, **`8` caracteres alfanuméricos sem ambíguos** (`XXXX-XXXX`), `HMAC-SHA256`, bloqueio após **`5` tentativas inválidas** persistidas no PostgreSQL; código mantido **apenas em memória** (some no `F5`) |
| **Edição simultânea da próxima data** | Controle otimista com coluna **`version`** simples (mantida viva ao limpar data) |
| **Limpeza da próxima data no reencontro** | Limpa se confirmação ocorrer **`≤ 48 h`** da data planejada (ou após ela); preserva se **`> 48 h`** |
| **Badge pós-reencontro** | Início imediato de *"0 dias desde o último encontro"* + badge ***"Reencontro hoje!"*** por **`< 24 h` UTC** |
| **Polling da confirmação** | **`2,5–3 s`** apenas em `CHALLENGE_OPEN` + `!document.hidden` (`60 req/min` usuário, `100 req/min` IP) |
| **Sessão de login & Argon2id** | Sessão **`14 dias`** (revogável no banco, hash `SHA-256`); Argon2id **`m=19456 KiB, t=2, p=1`**, senha **`10–128` caracteres** |
| **Limpezas e retenção** | `Idempotency-Key`: **`48 h`** · Sessões expiradas: **`7 dias` pós-expiração** · Convites/sessões encerrados: **`30 dias`** · Backups `pg_dump` criptografados: **`14 dias`** (RPO `≤ 24 h` / RTO `≤ 2 h`) |
| **Timeout de *cold start*** | Aviso calmo após **`> 3 s`**; timeout do cliente HTTP em **`45 s`** antes de retry seguro |
| **Temas visuais (`ADR-013`)** | **Claro + Escuro + `Sistema`** (`prefers-color-scheme`), chave `localStorage` **`entre-nos-theme`**, `public/theme-init.js` externo síncrono `'self'` (zero script inline) |
| **Recursos ausentes no MVP** | Zero geolocalização, zero WebSocket/SSE, zero *"Juntos agora"*, zero código curto de convite, zero *"esqueci minha senha"*, zero Web Push, zero analytics, zero *"último acesso"* |

---

## 2. Requisitos Funcionais do MVP (`RF-01` a `RF-30`)

Prioridades: **`Must`** (obrigatório no MVP) · **`Should`** (importante no MVP, simplificável sem quebrar o núcleo).

### A. Contas e Autenticação
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-01** | Permitir criar conta individual com e-mail, senha (`10–128` chars) e nome de exibição (`display_name ≤ 30` chars), mediante aceite explícito de privacidade/termos. | Must | R7, R10 |
| **RF-02** | Permitir autenticar usuário (login) via autenticação própria no FastAPI (cookie `HttpOnly; Secure; SameSite=Lax`, sessão `14 d`). | Must | R7, R10 |
| **RF-03** | Permitir encerrar sessão (logout), invalidando a sessão no servidor e limpando dados privados em memória/cache/SW. | Must | R7, R10 |
| **RF-04** | Permitir editar `display_name` e configurar opcionalmente o fuso horário IANA do perfil (exibido ao parceiro apenas se informado). | Should | R10 |

### B. Vínculo e Convite (Link Exclusivo)
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-05** | Permitir ao usuário sem vínculo ativo gerar **exclusivamente** um **link de convite** único `/convite#<token>` com validade de `24 h` (`CSPRNG ≥ 128 bits`). | Must | R7, R10 |
| **RF-06** | Permitir cancelar um convite pendente ou gerar um novo (invalidando automaticamente o anterior). | Must | R7 |
| **RF-07** | Ao abrir um link válido e autenticado, exibir **prévia de consentimento** (via `POST /api/v1/invites/preview`, sem e-mail nem IDs internos) com identificação básica de quem convidou e o que será compartilhado. | Must | R10 |
| **RF-08** | Permitir aceitar ou recusar o convite; o aceite cria o vínculo bilateral de forma atômica no servidor (`pair_members`) e invalida o convite. | Must | R7, R8, R10 |
| **RF-09** | Impedir vínculo se qualquer uma das contas já tiver vínculo ativo e exibir erro genérico para convites inválidos, expirados, cancelados ou já usados. | Must | R7, R10 |

### C. Encontro Planejado e Contadores
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-10** | Permitir a qualquer membro do vínculo definir uma data/hora para o próximo encontro (armazenada em UTC `TIMESTAMPTZ` no servidor). | Must | R2, R3, R7 |
| **RF-11** | Permitir a qualquer membro editar ou cancelar a data planejada, registrando autoria (`updated_by`) e validando controle otimista (`version`). | Must | R2, R3, R7 |
| **RF-12** | Exibir a contagem regressiva oficial até o próximo encontro convertida para o fuso local (e opcionalmente o fuso do parceiro, se salvo no perfil). | Must | R2, R3, R9 |
| **RF-13** | Quando a data/hora planejada passar sem confirmação mútua, exibir estado *"A data chegou — esperando vocês"* sem zerar nem registrar encontro automaticamente. | Must | R1, R2, R5 |
| **RF-14** | Exibir contador *"dias desde o último encontro"* com base no servidor; antes do 1º reencontro, exibir estado vazio *"Aguardando o 1º reencontro"*. | Must | R2, R3, R6 |
| **RF-15** | Nas primeiras `24 h` UTC após confirmação de reencontro, iniciar imediatamente *"0 dias desde o último encontro"* e exibir o badge ***"Reencontro hoje!"***. | Must | R2, R3, R9 |

### D. Reencontro Compartilhado e Proximidade (QR Dinâmico + Código Curto)
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-16** | Permitir a qualquer membro iniciar uma sessão de reencontro (`3 min`), **com ou sem** data planejada cadastrada. | Must | R1, R4, R7 |
| **RF-17** | Exibir ao iniciador o desafio efêmero composto por **QR Code dinâmico** (rotação `20 s`, *grace* de `5 s` invisível) e **código curto digitável** (`XXXX-XXXX`, `8 chars`, só em memória no reload). | Must | R5, R7, R9 |
| **RF-18** | Permitir ao parceiro confirmar presença lendo o QR dinâmico (com permissão *just-in-time* de câmera) **ou** digitando o código curto válido. | Must | R1, R4, R5, R10 |
| **RF-19** | Validar no servidor que iniciador ≠ confirmador, ambos pertencem ao mesmo vínculo ativo e a sessão/desafio está dentro do prazo (`NOW() <= expires_at`), bloqueando após `5` erros persistidos e encerrando a contagem apenas após ambas as partes confirmarem. | Must | R1, R2, R3, R4, R5, R7 |
| **RF-20** | Permitir cancelar manualmente a sessão aberta em **1 toque** e expirar automaticamente sessões vencidas sem criar registro de reencontro. | Must | R5, R7, R9 |
| **RF-21** | Atualizar o estado da confirmação via **polling HTTP curto (`2,5–3 s`)** exclusivamente enquanto `status === 'CHALLENGE_OPEN'` e `!document.hidden`. | Must | R2, R9 |

### E. Histórico e Sincronização
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-22** | Registrar cada reencontro confirmado no histórico de forma imutável (*append-only*) durante o vínculo ativo, usando `NOW()` UTC do servidor, `meeting_type` (`PLANNED`/`SURPRISE`) e `planned_for_utc_snapshot`. | Must | R2, R3, R6, R7 |
| **RF-23** | Permitir visualizar a lista cronológica dos encontros confirmados (e, se houver vínculos encerrados, a seção separada ***"Vínculos anteriores"*** em somente leitura). | Must | R6, R9 |
| **RF-24** | Ressincronizar os dados da tela principal ao abrir/retornar ao app (`visibilitychange` e `online`); em modo *offline*, manter consulta **somente leitura**. | Must | R2, R3, R9 |
| **RF-25** | Garantir que falhas de rede, duplo clique ou retentativas (`Idempotency-Key`, retenção `48 h`) não gerem registros duplicados nem estados inconsistentes. | Must | R7, R8 |
| **RF-26** | Exibir claramente o estado atual de conexão/sincronização (*online*, *sincronizando*, *offline*, *cold start*) e da confirmação (*aguardando*, *expirada*, *bloqueada*, *cancelada*, *confirmada*). | Must | R9 |

### F. Privacidade, Desvinculação e Exclusão (LGPD — Alternativa D)
| ID | Requisito Funcional | Prioridade | Regras Inv. |
| :--- | :--- | :---: | :--- |
| **RF-27** | Coletar consentimento explícito e contextualizado no cadastro, no aceite do vínculo e antes de abrir a câmera; não exibir *"último acesso"* e não usar rastreadores/analytics. | Must | R10 |
| **RF-28** | Permitir **encerrar vínculo** (confirmação em **2 passos**) mantendo ambas as contas ativas, cancelando sessão aberta e arquivando o histórico em ***"Vínculos anteriores"*** (somente leitura). | Must | R6, R7, R10 |
| **RF-29** | Permitir ao usuário **exportar seus dados pessoais** em formato JSON estruturado (`RFP-03`) antes de excluir a conta ou quando desejar. | Must | R10 |
| **RF-30** | Permitir **excluir a conta** (**2 passos** + senha atual): se o parceiro mantiver a conta, aplicar **anonimização irreversível** preservando apenas marcos de datas como *"Parceiro anterior"*; se ambos excluírem, executar ***hard delete* total** da dupla. | Must | R6, R7, R10 |

---

## 3. Regras de Negócio Numeradas (`RN-01` a `RN-14`)

- **RN-01 (Exclusividade bilateral):** cada vínculo une exatamente 2 contas distintas e cada conta possui **no máximo 1 vínculo `ACTIVE`** por vez (podendo acumular vínculos encerrados em *"Vínculos anteriores"*).
- **RN-02 (Convite por link único):** convites existem apenas via link longo `/convite#<token>` (`CSPRNG ≥ 128 bits`, hash `SHA-256`), expiram em **`24 h`** e são de **uso único**; gerar novo convite invalida qualquer anterior pendente.
- **RN-03 (Autoridade temporal do servidor):** toda contagem, expiração e data confirmada usa exclusivamente **`NOW()` UTC (`TIMESTAMPTZ`)** do PostgreSQL. O relógio do aparelho nunca é fonte de verdade.
- **RN-04 (Edição livre com autoria e controle otimista):** qualquer membro pode definir, editar ou cancelar a próxima data sem confirmação mútua, registrando `updated_by`, `updated_at` e incrementando `version` (conflito simultâneo retorna `409`).
- **RN-05 (Exibição de fuso horário):** datas são convertidas para o fuso local de quem visualiza; o fuso IANA do parceiro só aparece se ele optar por salvá-lo no perfil.
- **RN-06 (Data ultrapassada):** ultrapassar a data/hora planejada nunca zera a contagem nem registra reencontro automaticamente.
- **RN-07 (Reencontro surpresa e regra das 48 h):** confirmar reencontro é permitido com ou sem próxima data planejada. Havendo data planejada: se a confirmação ocorrer **`≤ 48 h`** dela (ou após ela), ela é **limpa**; se **`> 48 h`** (viagem futura), é **preservada**.
- **RN-08 (Validação mútua obrigatória):** nenhum reencontro é concluído por uma só pessoa nem por sinal não validado; exige desafio efêmero válido + confirmação da segunda conta distinta (`confirmer_id <> initiator_id`).
- **RN-09 (Janela de sessão, QR e 5 erros):** sessão de reencontro dura **`3 min`**, com **QR dinâmico a cada `20 s`** (`+ 5 s` de *grace* invisível ao timer) e **código curto de `8 chars`** sem ambíguos; **`5` erros inválidos** bloqueiam a sessão (`MAX_ATTEMPTS`), persistidos no PostgreSQL.
- **RN-10 (Pós-reencontro imediato):** ao confirmar, o contador *"dias desde o último encontro"* inicia em **`0 dias`** com o badge ***"Reencontro hoje!"*** nas primeiras **`24 h` UTC** (sem estado separado *"Juntos agora"*).
- **RN-11 (Primeiro encontro sem histórico):** duplas recém-criadas veem *"Aguardando o 1º reencontro"* até a primeira confirmação real; sem data histórica manual.
- **RN-12 (Histórico imutável no vínculo ativo):** registros em `reunions` são *append-only* enquanto o vínculo estiver ativo; retentativas nunca duplicam (`UNIQUE(reunion_session_id)` + `Idempotency-Key` `48 h`).
- **RN-13 (Separação vínculo × conta — Alternativa D):** *encerrar vínculo* preserva contas e arquiva o histórico em leitura; *excluir conta* oferece export JSON prévio e anonimiza irreversivelmente na saída unilateral (ou *hard delete* total na bilateral).
- **RN-14 (Privacidade discreta e offline):** zero *"último acesso"*, zero analytics de terceiros, zero Web Push no MVP; *offline* permite apenas leitura do último estado sincronizado.

---

## 4. Síntese dos Requisitos Não Funcionais (Mensuráveis)

### 4.1 Operação, Portabilidade e Custo Zero (`RNF-OPE`)
| ID | Requisito | Métrica / Critério Verificável |
| :--- | :--- | :--- |
| **RNF-OPE-01** | Teto estrito de custo mensal | **R$ 0,00/mês** (sem cartão obrigatório, sem Redis/SMTP/APM pago e sem taxas de lojas). |
| **RNF-OPE-02** | Alertas de cota gratuita | **`70%`** = alerta de atenção · **`80%`** = ação obrigatória (banco, *compute*, banda HTTP e CI). |
| **RNF-OPE-03** | Zero *vendor lock-in* | 100% padrões abertos: PostgreSQL padrão, Docker/OCI, PWA/HTTP/REST; **0 SDKs proprietários** no domínio. |
| **RNF-OPE-04** | Evolução em 3 degraus | Nível 0 (otimizar queries/polling) → Nível 1 (migrar mesmo Docker/PG via `pg_dump`/restore) → Nível 2 (upgrade pago só mediante decisão do proprietário). |

### 4.2 Confiabilidade Percebida, Transparência e Suporte (`RNF-SUP`)
| ID | Requisito | Métrica / Critério Verificável |
| :--- | :--- | :--- |
| **RNF-SUP-01** | SLA realista e *cold start* | Meta operacional **≥ 95% mensal** (excluindo *sleep*/manutenção free tier); aviso após **`> 3 s`** e timeout cliente em **`45 s`**. |
| **RNF-SUP-02** | Ausência de *"esqueci minha senha"* | Aviso explícito no cadastro/login sobre inexistência de reset por e-mail no MVP + `autocomplete` compatível com gerenciadores de senha. |
| **RNF-SUP-03** | Seção *"Privacidade e seus dados"* | Escaneável em **≤ 1 tela no celular**, listando prazos reais (`48 h` idempotência, `7 d` sessões pós-expiração, `14 d` login/backups, `30 d` convites/sessões, zero analytics). |
| **RNF-SUP-04** | Tom de voz e ações sensíveis | Tom **afetuoso e direto** (zero jargão); cancelar sessão em **1 toque**; encerrar vínculo e excluir conta em **2 passos**. |
| **RNF-SUP-05** | Transparência da regra das 48 h | Celebração pós-confirmação deixa explícito se a próxima data foi **limpa (`≤ 48 h`)** ou **mantida (`> 48 h`)**. |

### 4.3 Documentação e Governança (`RNF-DOC`)
| ID | Requisito | Métrica / Critério Verificável |
| :--- | :--- | :--- |
| **RNF-DOC-01** | Estrutura padronizada `docs/` | Taxonomia oficial (`product/`, `architecture/`, `design/`, `security/`, `testing/`, `DECISIONS/`, `CHANGELOG.md`). |
| **RNF-DOC-02** | ADRs obrigatórios | 100% das decisões estruturais documentadas com 5 campos: *Status*, *Contexto*, *Alternativas avaliadas*, *Decisão* e *Consequências*. |
| **RNF-DOC-03** | `CHANGELOG.md` por marco | 1 entrada datada por fase/marco fechado. |
| **RNF-DOC-04** | Rastreabilidade ponta a ponta | **0** RFs *Must* sem teste · **0** RNFs sem método de verificação (`Objetivo → RF/RN → RNF → Teste → ADR`). |
| **RNF-DOC-05** | Didática em pt-BR | Glossário/notas didáticas para conceitos técnicos novos, adequados a estudante de Engenharia de Software. |
| **RNF-DOC-06** | Histórico Git legível | *Conventional Commits* (`feat:`, `fix:`, `docs:`, `test:`, `chore:`) e PRs com resumo claro. |

### 4.4 Desempenho (`RNF-DES`)
- **`GET /healthz`:** p95 **`≤ 25 ms`** (sem tocar no banco).
- **`GET /readyz`:** p95 **`≤ 150 ms`** (timeout `2 s`, `SELECT 1`).
- **Leituras** (Home, Histórico paginado 20 itens/pág., status de polling): p95 **`≤ 300 ms`**, payload JSON `≤ 20 KB`.
- **Mutações simples** (editar data, gerar/cancelar convite, logout): p95 **`≤ 450 ms`**.
- **Transações com lock (`SELECT ... FOR UPDATE`):** p95 **`≤ 700 ms`**.
- **Argon2id** (cadastro, login, exclusão com senha): p95 **`≤ 1.000 ms`** (custo alvo `150–400 ms`).
- **Orçamento de polling (`2,5–3 s` em `3 min`):** **`60–72 reqs/sessão`** (uso real ~7–20 reqs); pausa obrigatória em `document.hidden`.
- **Pool PostgreSQL:** **`pool_size` 3–5, `max_overflow` até teto `≤ 8` conexões/instância** (alinhado na Fase 5 para caber em free tier).
- ***Cold start*:** aviso visual após **`> 3 s`**; timeout único no cliente HTTP em **`45 s`**.

### 4.5 Confiabilidade e Resiliência (`RNF-CON`)
- **Disponibilidade realista:** **≥ 95% mensal** (melhor esforço free tier).
- **Durabilidade:** **0%** de perda de estado confirmado após restart/*sleep* (tudo no PostgreSQL; aplicação *stateless*).
- **Integridade ACID e idempotência:** **0 duplicidades** em concorrência/retry (`Idempotency-Key` `48 h`, `UNIQUE`, `SELECT ... FOR UPDATE`).
- **Sincronização temporal:** **`NOW()` UTC** do PostgreSQL em `TIMESTAMPTZ` (NTP do host gerenciado).
- **Backups e recuperação:** `pg_dump` diário criptografado via GitHub Actions com retenção de **`14 dias`**, **`RPO ≤ 24 h`** e **`RTO ≤ 2 h`** (validado por *restore drill*).

### 4.6 Manutenibilidade e Observabilidade (`RNF-MAN`)
- Monólito modular em camadas (`router → service → repository` + *Unit of Work*) com baixo acoplamento e fronteiras de features no frontend (ESLint `no-restricted-imports`).
- Logs estruturados em JSON com `request_id` de correlação e **redação automática** (zero PII/segredos/`request.body` bruto).
- Migrações **Alembic** 100% reversíveis (`upgrade → downgrade → upgrade`).
- Cobertura mínima de domínio no backend **≥ 80%** e execução obrigatória de testes de banco em **`postgres:16-alpine`**.

### 4.7 Experiência do Usuário, Acessibilidade e PWA (`RNF-UX`)
- **WCAG 2.1 AA em ambos os temas (`Claro` e `Escuro`):** contraste **`≥ 4,5:1`** (texto normal) e **`≥ 3:1`** (texto grande, bordas de input e foco); alvos de toque **`≥ 44×44 px`** com `gap ≥ 8 px`; **zoom `200%`** sem scroll horizontal em `360 px`; `aria-live` (`polite`/`assertive`); `prefers-reduced-motion`.
- **Core Web Vitals (4G simulado):** **`LCP ≤ 2,5 s`**, **`INP ≤ 200 ms`**, **`CLS ≤ 0,1`**.
- **Orçamento de bundle (gzip):** Home **`≤ 150 KB`** (JS `≤ 120 KB`, CSS **`≤ 25 KB`**), gerador QR **`≤ 15 KB`**, leitor QR *lazy* **`≤ 100 KB`**, fontes **`0 KB`** (*system font stack*).
- **Lighthouse mobile:** Performance **`≥ 90`**, Acessibilidade **`≥ 95`**, Boas Práticas **`≥ 95`**.
- **Compatibilidade:** iOS Safari **`16.4+`**, Android Chrome (2 últimas versões), viewports **`360–430 px`** prioritários (+ `max-w-[480px]` centralizado no desktop) e tratamento amigável de *in-app browsers*.
- **Usabilidade (piloto Fase 15):** **`SUS ≥ 75`**; `≥ 90%` concluem QR em `≤ 45 s`; `100%` concluem código curto em `≤ 60 s` e distinguem Export/Encerrar/Excluir.
- **Temas (`ADR-013`):** suporte oficial a **`Sistema / Claro / Escuro`** (salvo em `entre-nos-theme`, sem script inline via `public/theme-init.js`, QR sempre `#000000` / `#FFFFFF`).

### 4.8 Segurança e Privacidade (`RNFS`)
*(Detalhamento completo em [SECURITY.md](../security/SECURITY.md))*
- **Argon2id:** `m=19456 KiB, t=2, p=1` + semáforo de concorrência (`2` em 256 MB / `3` em 512 MB, `503 SERVER_BUSY`).
- **Rate limiting híbrido:** memória LRU/TTL (teto `10.000` chaves; polling **`60 req/min` usuário / `100 req/min` IP**) + PostgreSQL `failed_attempts` (`5` erros em `3 min`).
- **Transporte e cabeçalhos:** HTTPS/TLS `1.2+`, HSTS, **`CSP`** (`script-src 'self'; style-src 'self'; media-src 'self' blob:`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `frame-ancestors 'none'`, `Permissions-Policy` câmera `self`.
- **Segurança de cadeia de suprimentos (CI gratuita):** `pip-audit`, `npm audit --omit=dev`, `ruff`, `bandit` e `gitleaks`/Secret Scanning (0 CVEs High/Critical abertos).
