# Wireframes, Fluxos e Microcopy — Entre Nós

> **Status:** Oficial (Pré-Desenvolvimento aprovado — Fase 6 + harmonizações `#72` + Tema Escuro `#74`/`#84`)  
> **Escopo:** Mapa de navegação SPA, 6 wireframes *mobile-first* (`360 px`) com todos os estados críticos, matriz de mensagens de estado (**Regra 9**), guia de microcopy oficial e diretrizes de acessibilidade **WCAG 2.1 AA**.  
> **Documentos relacionados:** [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md) · [REQUIREMENTS.md](../product/REQUIREMENTS.md) · [USER_STORIES.md](../product/USER_STORIES.md) · [API.md](../architecture/API.md) · [SECURITY.md](../security/SECURITY.md)

---

## 1. Princípios de Experiência e Títulos de Aba Discretos

- **Zero UI otimista crítica:** nenhuma tela exibe sucesso de reencontro, vínculo, edição de data ou exclusão antes da resposta autoritativa do servidor (**Regras 1, 2, 4 e 7**).
- **Zero *dark patterns*:** nenhum checkbox pré-marcado, botões `Cancelar` / `Recusar` / `Voltar` sempre com peso visual claro, e atalho para **Exportar JSON** visível antes da exclusão de conta (**Regra 10**).
- **Títulos de aba discretos (`<title>`):** usar apenas nomes neutros — **nunca** expor nome do parceiro, contagem regressiva ou token na aba ou no histórico do navegador:
  - `Entre Nós` (Home / auth)
  - `Conectar — Entre Nós`
  - `Reencontro — Entre Nós`
  - `Histórico — Entre Nós`
  - `Privacidade — Entre Nós`
- **Sem *scope creep*:** zero geolocalização/GPS, zero Web Push, zero *"último acesso"*, zero analytics/rastreadores, zero código curto de convite, zero estado *"Juntos agora"*, zero recuperação automática de senha no MVP.

---

## 2. Mapa de Navegação SPA (Mermaid)

```mermaid
flowchart TD
    Start["Acesso inicial ao app"] --> AuthCheck{"Sessão ativa?"}
    InviteLink["Link /convite#token"] --> InAppCheck{"In-app browser?"}
    InAppCheck -->|"Sim"| CopyHint["Aviso: abrir no Safari ou Chrome"]
    CopyHint --> InviteAuth{"Sessão ativa?"}
    InAppCheck -->|"Não"| InviteAuth

    InviteAuth -->|"Não"| Login["/entrar (token em location.state)"]
    InviteAuth -->|"Sim"| InvitePreview["/convite (prévia mínima ou erro genérico)"]
    InvitePreview -->|"Aceitar vínculo"| Home["/ (Home)"]
    InvitePreview -->|"Recusar ou erro"| Connect["/conectar"]

    AuthCheck -->|"Não"| Login
    Login -->|"Criar conta"| Register["/cadastro"]
    Register -->|"Sucesso"| Connect
    Login -->|"Sem vínculo ativo"| Connect
    Login -->|"Com vínculo ativo"| Home

    Connect -->|"Gerar ou aguardar link 24 h"| Connect
    Connect -->|"Vínculo aceito"| Home

    Home -->|"Confirmar reencontro"| Reunion["/reencontro"]
    Reunion -->|"Confirmado, cancelado 1 toque ou expirado"| Home
    Home -->|"Ver histórico"| History["/historico"]
    Home -->|"Privacidade e dados"| Privacy["/privacidade"]
    History -->|"Vínculos anteriores"| PrevPairs["/vinculos-anteriores"]
    Privacy -->|"Vínculos anteriores"| PrevPairs
    PrevPairs -->|"Voltar (history.back ou /privacidade)"| Privacy
    Privacy -->|"Encerrar vínculo"| Connect
    Privacy -->|"Excluir conta"| Login
    Privacy -->|"Sair (Logout)"| Login
```

> **Rotas reservadas ao FastAPI (fora do SPA):** `/api/*` (JSON `404` se inexistente, nunca `index.html`), `/healthz` e `/readyz`.  
> **Segurança do link de convite:** o token trafega no fragmento **`/convite#<token>`** (nunca em query string `?token=`). Assim que a SPA lê o fragmento, limpa a URL com `history.replaceState` e, se o usuário estiver deslogado, transporta o token **apenas em memória** via `location.state` para `/entrar` ou `/cadastro` (nunca `localStorage`).

---

## 3. Wireframes Mobile-First Estruturados (360 px)

> Representações textuais estruturais válidas para os dois temas (**Claro** e **Escuro**). Todo botão e link interativo respeita **`≥ 44×44 px`**, `gap ≥ 8 px`, `dvh` e `safe-area`.

### Tela 1 — Autenticação (`/entrar` e `/cadastro`)

```text
+----------------------------------+  360 px
|           Entre Nós              |  logo textual simples (system font)
|   Um espaço só de vocês dois.    |
|----------------------------------|
|  [ Entrar ]     [ Criar conta ]  |  abas ≥ 44 px
|                                  |
|  * Campos extras no cadastro:    |
|    Nome ou apelido (2–30 chars)  |  autocomplete="name"
|    [ ________________________ ]  |
|    Fuso horário (detectado)      |  IANA opcional (ex.: America/Sao_Paulo)
|                                  |
|  E-mail                          |  autocomplete="email"
|  [ __________________________ ]  |
|                                  |
|  Senha (mín. 10 caracteres)      |  autocomplete="current-password" / "new-password"
|  [ ___________________ (ver) ]   |  botão mostrar/ocultar ≥ 44 px
|                                  |
|  [ ] Li e concordo com os Termos |  cadastro: SEM pré-marcação!
|      e o Aviso de Privacidade.   |  (dados mínimos, zero rastreadores)
|                                  |
|  (i) Não há recuperação de senha |  transparência MVP (RNF-SUP-02)
|      automática nesta versão.    |
|      Guarde sua senha em um      |
|      gerenciador seguro.         |
|                                  |
|  [       Entrar / Criar       ]  |  PrimaryButton (≥ 48 px)
|                                  |
|  * Erro neutro (anti-enumeração):|
|    "E-mail ou senha inválidos."  |
+----------------------------------+
```

### Tela 2 — Conectar (`/conectar` e `/convite#<token>`)

```text
+--- Estado A: /conectar (sem vínculo) ---+
|  [StatusBanner: Sincronizado agora]     |
|  Olá, [Nome]               [Privacidade]|
|-----------------------------------------|
|  (ícone 2 pessoas)                      |
|  Ainda não conectados                   |
|  Gere um link exclusivo para convidar   |
|  sua pessoa. Vale por 24 h e uso único. |
|                                         |
|  [     Gerar link de convite     ]      |  PrimaryButton
|                                         |
|  * Enquanto PENDING:                    |
|  +-----------------------------------+  |
|  | Aguardando aceite · expira 23h58m |  |  info + ícone ampulheta
|  | (link visível só logo após gerar) |  |
|  | [ Compartilhar ]   [ Copiar link ]|  |  ≥ 44 px, gap-2
|  | [       Cancelar convite        ] |  |  borda --border-input
|  +-----------------------------------+  |
+-----------------------------------------+

+--- Estado B: /convite#<token> ----------+
|  * Se in-app browser (WhatsApp/IG/TT):  |
|  +-----------------------------------+  |
|  | Para usar câmera e login sem      |  |  InAppBrowserNotice
|  | falhas, abra no Safari ou Chrome. |  |  (copia link c/ #<token> intacto!)
|  | [          Copiar link          ] |  |
|  +-----------------------------------+  |
|                                         |
|  * Válido + autenticado (POST preview): |
|  +-----------------------------------+  |
|  | Convite de [display_name]         |  |  ZERO e-mail / ZERO IDs internos
|  | Ao aceitar, vocês compartilharão: |  |
|  | • Próxima data e contadores       |  |
|  | • Confirmação mútua de reencontro |  |
|  | • Histórico de encontros juntos   |  |
|  | [       Aceitar vínculo       ]   |  |  PrimaryButton
|  | [           Recusar           ]   |  |  peso visual claro
|  +-----------------------------------+  |
|                                         |
|  * Inválido, expirado ou já usado:      |
|    "Este link não é válido ou já        |  erro genérico único (anti-enumeração)
|     expirou. Peça um novo ao seu par."  |
|  * Se abriu o próprio link:             |
|    "Este convite foi criado por você.   |
|     Envie o link para sua pessoa."      |
+-----------------------------------------+
```

### Tela 3 — Home (`/`) — Todos os Estados Críticos

```text
+----------------------------------+  360 px
| [StatusBanner — altura reservada]|  online / "Offline · dados de 14:20" / ColdStart > 3 s
| Entre Nós            [Privacidade]|
|----------------------------------|
|  * Se parceiro abriu sessão:     |
|  +------------------------------+|
|  | [Nome] iniciou um reencontro ||  banner destaque info
|  | [     Responder agora      ] ||
|  +------------------------------+|
|                                  |
|  +------------------------------+|  CountdownHero (min-h + tabular-nums)
|  |  VARIAÇÕES DO ENCONTRO:      ||
|  |  1) Data futura:             ||
|  |     Faltam                   ||
|  |     12 dias                  ||  44 px tabular-nums
|  |     04 h · 18 min            ||
|  |     20:00 no seu horário     ||
|  |     21:00 p/ [Nome] (Lisboa) ||  só se partner_timezone informado e diferente
|  |     Atualizado por [Nome]    ||
|  |  2) Sem data:                ||
|  |     Sem próxima data marcada ||
|  |     [ Marcar próximo encontro]||
|  |  3) Data ultrapassada:       ||  warning + ícone calendário
|  |     Data prevista já passou. ||  (NUNCA encerra nem registra sozinho!)
|  |     Confirmem juntos ou      ||
|  |     atualizem a data.        ||
|  |                              ||
|  |  [ Editar data ]             ||  offline: disabled + rótulo "Requer internet"
|  +------------------------------+|
|                                  |
|  +------------------------------+|  Bloco Complementar
|  | • 1º uso sem histórico:      ||
|  |   "Aguardando o 1º           ||
|  |    reencontro"               ||
|  | • Com histórico:             ||
|  |   "28 dias desde o último    ||
|  |    encontro"                 ||
|  | • < 24 h pós-confirmação:    ||
|  |   [★ Reencontro hoje!]       ||  --badge-today-bg / --badge-today-text
|  |   "0 dias desde o último"    ||
|  +------------------------------+|
|                                  |
|  [    Confirmar reencontro    ]  |  PrimaryButton (offline: "Requer internet")
|  [       Ver histórico        ]  |  botão secundário ≥ 44 px
+----------------------------------+
|  * Modal/Sheet "Editar data":    |
|    Data/hora + fuso IANA local   |
|    Se 409 MEETING_VERSION_       |
|    CONFLICT: "Seu par acabou de  |
|    atualizar esta data" + versão |
|    atual exibida +               |
|    [Manter do par] /             |
|    [Salvar minha alteração]      |
|    [ Remover data ] (discreto)   |
+----------------------------------+
```

### Tela 4 — Reencontro (`/reencontro`) — Pessoa A e Pessoa B

```text
+--- Pessoa A (Iniciou) ---+              +--- Pessoa B (Valida) ---+
| [Status: Aguardando · 02:41]            | [Status: Sessão aberta · 02:41]
|----------------------------------|      |----------------------------------|
|  Mostre este QR para [Nome]      |      |  Confirmar que estão juntos      |
|                                  |      |                                  |
|  +----------------------------+  |      |  * Passo 1 (just-in-time):       |
|  |                            |  |      |  +----------------------------+  |
|  |     [  QR CODE PURO  ]     |  |      |  | Usamos a câmera só agora   |  |
|  |     #000000 / #FFFFFF      |  |      |  | p/ ler o QR. Nada é salvo  |  |
|  |   quiet zone ≥ 16 px       |  |      |  | ou enviado.                |  |
|  +----------------------------+  |      |  | [    Permitir câmera     ] |  |
|  Novo QR em 14 s  [======----]   |      |  | [  Digitar código curto  ] |  |
|  (<progress>/SVG/CSSOM — 20 s;   |      |  +----------------------------+  |
|   +5 s de grace invisíveis!)     |      |  (<video playsInline muted       |
|  "Mostre esta tela apenas p/ o   |      |   autoPlay> no scanner lazy)     |
|   seu par. Aumente o brilho se   |      |                                  |
|   o leitor tiver dificuldade."   |      |  * Fallback imediato (ou negada):|
|                                  |      |  Código de 8 caracteres          |
|  Ou informe o código curto:      |      |  [  A7K9 - M4P2  ]  (font-mono)  |
|  +----------------------------+  |      |  (autocomplete/autocorrect/      |
|  |       A7K9 - M4P2          |  |      |   spellcheck desligados!)        |
|  +----------------------------+  |      |  Tentativas restantes: 4 de 5    |
|  * Se houve reload (F5):         |      |                                  |
|    QR segue ativo acima!         |      |  * Após validar QR ou código:    |
|    "Por segurança, o código      |      |  +----------------------------+  |
|    curto sumiu ao recarregar.    |      |  | [ Confirmar que estamos    |  |
|    Se precisar, cancele e gere   |      |  |   juntos                 ] |  |
|    um novo em 1 toque."          |      |  +----------------------------+  |
|                                  |      |                                  |
|  [ Cancelar solicitação ]        |      |  [ Cancelar solicitação ]        |
|  (1 toque!)                      |      |  (1 toque!)                      |
+----------------------------------+      +----------------------------------+
|  * Celebração (após servidor confirmar BOTH_CONFIRMED, reduced-motion ok): |
|    [✓✓] Reencontro confirmado pelos dois!                                  |
|    Registrado em [data/hora oficial].                                      |
|    • Se ≤ 48 h / atrasada: data limpa (ver microcopy §5c).                 |
|    • Se > 48 h (surpresa): próxima viagem mantida (ver microcopy §5c).     |
|    [ Ver no histórico ]   [ Ir para o início ]                             |
+----------------------------------------------------------------------------+
```

> **Nota CSP sobre a barra do timer (`20 s`):** **proibido** `style={{ width: `${pct}%` }}` inline no React. Implementar com elemento nativo **`<progress max="20" value="..." />`** estilizado em CSS externo, **SVG `stroke-dashoffset`** ou atualização via **CSSOM (`ref`)**, garantindo **0 violações** de `style-src 'self'`.

### Tela 5 — Histórico (`/historico`) e *"Vínculos anteriores"* (`/vinculos-anteriores`)

```text
+--- /historico (vínculo ativo) ---+      +--- /vinculos-anteriores ---+
| < Voltar           Histórico     |      | < Voltar  Vínculos anteriores    |
|----------------------------------|      | (history.back(); fallback        |
|  (cadeado) Registro fixo         |      |  para /privacidade)              |
|  Enquanto o vínculo está ativo,  |      |----------------------------------|
|  o histórico não é alterado.     |      |  [Badge: Somente leitura]        |
|                                  |      |                                  |
|  * Ordem cronológica reversa:    |      |  +----------------------------+  |
|  +----------------------------+  |      |  | Parceiro anterior          |  |
|  | 14 nov 2026 · 19:42        |  |      |  | (ou nome se conta ativa)   |  |
|  | [Planejado]  ✓ pelos dois  |  |      |  | mar/2026 – jun/2026        |  |
|  | 28 dias após o anterior    |  |      |  | • 12 jun 2026 [Planejado]  |  |
|  +----------------------------+  |      |  | • 03 mai 2026 [Surpresa]   |  |
|  +----------------------------+  |      |  | • 15 mar 2026 [1º encontro]|  |
|  | 17 out 2026 · 21:05        |  |      |  +----------------------------+  |
|  | [Surpresa]   ✓ pelos dois  |  |      |                                  |
|  | Primeiro encontro          |  |      |  * Se vínculo sem encontros:     |
|  | registrado!                |  |      |    "Nenhum reencontro registrado |
|  +----------------------------+  |      |     neste vínculo."              |
|                                  |      |                                  |
|  * Se vazio: "Aguardando o 1º    |      |  * Se nenhum vínculo encerrado:  |
|    reencontro."                  |      |    EmptyState discreto           |
+----------------------------------+      +----------------------------------+
```

### Tela 6 — Privacidade (`/privacidade`) — ≤ 1 Tela + Aparência + 3 Cartões Separados

```text
+----------------------------------+  360 px
| < Voltar            Privacidade  |
|----------------------------------|
|  Meu perfil                      |
|  Nome: [Nome] · Fuso: [IANA]     |  editar display_name (2–30) / fuso
|  [       Sair da conta        ]  |  logout (limpa sessão, caches e SW)
|----------------------------------|
|  Aparência                       |  seletor tema (entre-nos-theme)
|  [Sistema] [Claro] [Escuro]      |  radiogroup, min-h-11, gap-2
|  "Salvo apenas neste aparelho."  |
|----------------------------------|
|  Privacidade e seus dados        |  (escaneável em ≤ 1 tela — RNF-SUP-03)
|  • Sem rastreadores, sem GPS,    |
|    sem "último acesso".          |
|  • Chaves anti-duplicação: 48 h. |
|  • Sessões expiradas: 7 d        |  (login ativo: até 14 d)
|    pós-expiração.                |
|  • Convites/sessões encerr.: 30d.|
|  • Backups criptografados: 14 d. |
|  [     Vínculos anteriores    ]  |  acesso leitura de vínculos passados
|----------------------------------|
|  1. Exportar meus dados (JSON)   |  cartão neutro (info/surface)
|     Baixa uma cópia dos seus     |
|     dados. Não apaga nada.       |
|     [   Baixar arquivo JSON   ]  |  pós-download: "Guarde em local seguro;
|----------------------------------|  o arquivo salvo está em texto legível."
|  2. Encerrar vínculo             |  cartão warning (separado!)
|     Desconecta vocês dois. As    |
|     contas seguem ativas e o     |
|     histórico fica só leitura.   |
|     [    Encerrar vínculo     ]  |  → ConfirmDialog2Step (avisa sessão aberta)
|----------------------------------|
|  3. Excluir minha conta          |  cartão danger (afastado da zona fácil!)
|     Ação irreversível: seus      |
|     dados pessoais são removidos |
|     e anonimizados; se os dois   |
|     excluírem, tudo é apagado.   |
|     [   Excluir minha conta   ]  |  → ConfirmDialog2Step:
+----------------------------------+    Passo 1: [Exportar JSON antes]
                                        Passo 2: resumo claro + [Senha atual]
                                                 + [Excluir definitivamente]
```

---

## 4. Matriz de Clareza dos Estados do Sistema (Regra 9)

| Gatilho | Texto humano (pt-BR, sem jargão) | Sinalização multimodal (não só cor) | Ação oferecida |
| :--- | :--- | :--- | :--- |
| Online e atualizado | *"Sincronizado agora"* (ou *"Atualizado às HH:MM"*) | Ícone nuvem + check, texto discreto | Uso normal |
| Sincronizando | *"Atualizando informações…"* | Indicador suave (estático em `reduced-motion`) + rótulo | Aguardar |
| *Cold start* (`> 3 s`) | *"Acordando o servidor, só um instante…"* | Ícone relógio + aviso calmo (`warning`) | Aguardar (timeout `45 s`) |
| *Offline* (cache local) | *"Sem conexão · Mostrando o último estado salvo (somente leitura)"* | Faixa persistente `--offline-bg` + ícone sem Wi-Fi | **Tentar reconectar** (botões críticos com rótulo `Requer internet`) |
| Convite pendente | *"Aguardando sua pessoa aceitar · expira em [prazo]"* | Card `--info-bg` + ícone ampulheta | **Compartilhar**, **Copiar**, **Cancelar convite** |
| Convite inválido/expirado | *"Este link não é válido ou já expirou. Peça um novo ao seu par."* | Ícone alerta + texto neutro | **Voltar ao início** |
| Data ultrapassada | *"Data prevista já passou. Confirmem juntos ou atualizem a data."* | `--warning-bg` + ícone calendário | **Confirmar reencontro** / **Editar data** |
| Aguardando parceiro | *"Aguardando [nome] validar e confirmar · expira em mm:ss"* | Card ativo + ícone 2 pessoas + timer textual | **Mostrar QR / Código**, **Cancelar (1 toque)** |
| QR rotacionado | *"O QR acabou de atualizar. Escaneie novamente ou use o código curto."* | Ícone atualizar + tom neutro | **Digitar código curto** |
| Câmera negada / indisponível | *"Sem acesso à câmera. Você pode confirmar digitando o código curto."* | Ícone teclado/câmera + aviso neutro | **Digitar código curto** + dica de Ajustes |
| Sessão expirada (`3 min`) | *"O tempo acabou por segurança. Nenhum reencontro foi registrado."* | Ícone relógio expirado + texto direto | **Iniciar nova confirmação** |
| Bloqueio por 5 erros | *"Muitas tentativas seguidas. Por segurança, esta confirmação foi encerrada."* | `--danger-bg` + ícone escudo | **Iniciar nova confirmação** |
| Cancelamento de sessão | *"A solicitação de reencontro foi cancelada."* | Ícone fechar + tom neutro | **Voltar** / **Iniciar nova** |
| Falha de rede / *retry* seguro | *"A conexão oscilou por aqui. Sua tentativa está segura e não será duplicada."* | Ícone alerta + status de verificação | **Tentar novamente** (mesma `Idempotency-Key`) |
| `409 MEETING_VERSION_CONFLICT` | *"Seu par acabou de atualizar esta data. Confira a versão mais recente."* | `--warning-bg` + ícone atualizar | **Manter do par** / **Salvar minha alteração** |
| `429 RATE_LIMITED` | *"Muitas tentativas seguidas. Aguarde alguns instantes e tente de novo."* | Ícone escudo/relógio + `Retry-After` | Aguardar |
| `503 SERVER_BUSY` | *"Muitas confirmações ao mesmo tempo agora. Tente novamente em instantes."* | `--warning-bg` + aviso calmo | **Tentar novamente** |
| Reencontro confirmado | *"Reencontro confirmado pelos dois! Registrado em [data/hora oficial]."* | Ícone check duplo + badge *"Reencontro hoje!"* (`24 h`) | **Ver no histórico** / **Início** |
| *In-app browser* | *"Para usar câmera e login sem falhas, abra no Safari ou Chrome."* | Ícone navegador externo + card leve | **Copiar link** |

*(Em erro `500` inesperado, exibir mensagem humana tranquila + referência curta `request_id` apenas em detalhe discreto para suporte — nunca exibir stack trace ou código SQL.)*

---

## 5. Guia de Microcopy Oficial — Os 6 Momentos Mais Sensíveis

Tom aprovado: **afetuoso e direto** (humano, calmo e sem exagero poético).

1. **1º uso sem histórico (`RF-14`):**
   - *"Aguardando o 1º reencontro"* — *"Quando vocês confirmarem juntos pela primeira vez, o registro aparecerá aqui."*
2. **Data planejada ultrapassada (`RF-13`):**
   - *"Data prevista já passou"* — *"Não encerramos a contagem sozinhos. Quando estiverem juntos, confirmem o reencontro — ou atualizem a próxima data."*
3. **Celebração pós-reencontro (`RF-15`, regra das `48 h`):**
   - **Data limpa (`≤ 48 h` ou atrasada):** *"Vocês confirmaram juntos! Quando quiserem, é só marcar uma nova data."*
   - **Viagem futura preservada (`> 48 h`):** *"Esse momento já está no histórico de vocês. Como o próximo encontro marcado está a mais de 48 horas, mantivemos essa data combinada."*
   - **Reencontro surpresa (sem data planejada):** *"Que bom! Esse reencontro surpresa já está salvo no histórico de vocês."*
4. **Falha de rede / *retry* sem duplicação (`RF-25`, Regra 8):**
   - *"A conexão oscilou por aqui"* — *"Não conseguimos confirmar agora, mas sua tentativa está segura e não será duplicada. Verifique a internet e tente novamente."*
5. **Encerrar vínculo — 2 passos (`RF-28`, Alternativa D):**
   - *"Quer mesmo encerrar este vínculo?"* — *"Vocês deixam de compartilhar datas e confirmações imediatamente. Qualquer sessão de reencontro aberta será cancelada. As duas contas continuam ativas e os encontros já confirmados ficam em 'Vínculos anteriores' (somente leitura)."*
6. **Excluir conta — 2 passos + export prévio + senha atual (`RF-29`, `RF-30`, Alternativa D):**
   - Atalho visível antes da confirmação: *"Baixar meus dados (JSON) antes de excluir"*
   - **Unilateral:** *"Seus dados pessoais (nome, e-mail, fuso e acesso) serão apagados de forma irreversível. Para preservar a memória da outra pessoa, apenas as datas dos encontros já confirmados permanecem como 'Parceiro anterior'."*
   - **Bilateral:** *"Como não restará nenhuma conta ativa nesse vínculo, todos os dados e registros serão apagados definitivamente. Cópias de segurança criptografadas são sobrescritas automaticamente em até 14 dias."*

---

## 6. Acessibilidade, Ergonomia e Metas de Validação (Fase 15)

- **WCAG 2.1 AA:** contraste verificado nos **2 temas** (Claro e Escuro — ver [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)), zoom **200%** em **`320–360 px`** sem scroll horizontal, `Tab`/`Shift+Tab`/`Enter`/`Esc` em 100% dos fluxos, zero *keyboard traps* e foco restaurado ao fechar modais.
- **`aria-live` sem poluição:**
  - `polite`: *"Sincronizado"*, *"QR atualizado"*, aviso de *cold start* (nunca anunciar cada tick do polling `2,5–3 s`!).
  - `assertive`: *offline* súbito, erro de confirmação, sessão expirada, *rate limit*, reencontro confirmado.
- **`prefers-reduced-motion`:** celebração, transições e carregamentos substituídos por estados estáticos ou *fade* `≤ 150 ms`.
- **Formatação inteligente de dados:** `display_name` (`2–30` chars, truncamento `ellipsis` com `min-width: 0`); fusos IANA convertidos com **`Intl.DateTimeFormat`** nativo (`0 KB` extra); `updated_by = NULL` exibido como *"Parceiro anterior"* (nunca `null` ou UUID).
- **Metas de homologação (dupla piloto real — 1 Android + 1 iOS, Fase 15):**
  - Convite `24 h`: **≥ 90%** concluem sem ajuda em **≤ 2 min**.
  - Editar data / fuso: **100%** em **≤ 20 s**, zero confusão de fuso.
  - Reencontro QR (`20 s + 5 s`): **≥ 90%** na 1ª tentativa em **≤ 45 s** (**nos temas Claro e Escuro**, inclusive brilho baixo).
  - Código curto (`8 chars / 3 min`): **100%** em **≤ 60 s**, zero ambiguidade visual.
  - Cancelamento em 1 toque: **100%** em **≤ 5 s**.
  - Compreensão de estados *offline* / espera / Exportar × Encerrar × Excluir: **100%**.
  - Satisfação percebida: **`SUS ≥ 75`**.
