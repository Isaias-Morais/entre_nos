# Roteiro de Homologação com Dupla Piloto — Fase 15 (`MVP-20`)

> **Objetivo:** Validar o **Entre Nós** em aparelhos reais (**1 Android + 1 iOS**) antes da publicação definitiva (`v1.0.0-mvp`), garantindo leitura física confiável do QR nos **dois temas**, fluxos claros sem *in-app browser* quebrar o convite e **`SUS ≥ 75`**.  
> **Referências:** [TEST_PLAN.md](./TEST_PLAN.md) (§8) · [WIREFRAMES_AND_FLOWS.md](../design/WIREFRAMES_AND_FLOWS.md) · [AUDIT_F14.md](../security/AUDIT_F14.md)

---

## 1. Pré-requisitos Obrigatórios

- **URL HTTPS válida** (obrigatório para câmera `getUserMedia`, cookie `Secure`, instalação PWA e Service Worker). *Nunca teste câmera/SW em HTTP puro fora de `localhost`.*
- **2 smartphones reais:**
  - **Pessoa A:** Android (Chrome atualizado) ou iOS (Safari `16.4+`).
  - **Pessoa B:** o outro sistema operacional (par obrigatório **1 Android + 1 iOS**).
- **2 contas de teste** descartáveis (não use senhas pessoais reais nem e-mails sensíveis nos registros).
- **Ambiente preparado:** cronômetro simples, local com boa luz e um ambiente/quarto escuro para o teste de brilho baixo no **Tema Escuro**.
- **Regra de privacidade:** **zero gravação de tokens, senhas ou e-mails reais** em prints ou tabelas de achados.

---

## 2. Roteiro dos 9 Cenários Cronometrados

| # | Cenário | Passos resumidos | Meta oficial (`TEST_PLAN.md` §8) | Status / Tempo real |
| :---: | :--- | :--- | :--- | :---: |
| **1** | **Cadastro, aviso sem reset e convite 24 h** | Pessoa A cria conta (`display_name`, fuso opcional), confere aviso de ausência de *"esqueci minha senha"*, gera link `/convite#<token>` e compartilha. Pessoa B abre o link e aceita. | **`≥ 90%` em `≤ 2 min`** · zero e-mail na prévia | `[ ]` ___ s |
| **2** | ***In-app browser* (WhatsApp / Instagram)** | Enviar link `/convite#<token>` pelo WhatsApp/Instagram; abrir dentro do navegador embutido, conferir o aviso e tocar em **Copiar link** para abrir no Safari/Chrome. | Hash `#<token>` preservado intacto e limpo por `replaceState` após leitura | `[ ]` OK / Falha |
| **3** | **Próxima data e fuso horário** | Pessoa A define a próxima data (futura `> 48 h`); Pessoa B edita ou visualiza no próprio fuso horário e confere autoria (`updated_by`). | **`100%` em `≤ 20 s`** · conversão UTC correta | `[ ]` ___ s |
| **4** | **Reencontro via QR dinâmico (fluxo normal)** | Pessoa A abre `/reencontro` e mostra o QR; Pessoa B lê o cartão *just-in-time* da câmera, permite acesso e lê o QR (`<video playsInline muted autoPlay>`). | **`≥ 90%` em `≤ 45 s`** · sem erro CSP/worker | `[ ]` ___ s |
| **5** | **Código curto (`XXXX-XXXX`) + câmera negada + `F5`** | Pessoa B nega a câmera (ou opta pelo fallback), digita o código curto em `font-mono` (conferir teclado sem autocorreção). Testar também **`F5`** no lado A: QR segue ativo e código curto some com aviso calmo. | **`100%` em `≤ 60 s`** · `F5` não vaza código | `[ ]` ___ s |
| **6** | **Cancelamento em 1 toque** | Pessoa A inicia nova sessão de reencontro e toca em **Cancelar solicitação** (sem modal de 2 passos). | **`≤ 5 s`** · encerramento imediato | `[ ]` ___ s |
| **7** | **Regra das `48 h` e celebração** | Confirmar **1 encontro surpresa** (com viagem futura `> 48 h` preservada) e **1 encontro planejado** (`≤ 48 h`, data limpa); conferir badge ***"Reencontro hoje!"*** (`< 24 h` UTC). | **`100%`** compreendem se a próxima data foi limpa ou mantida | `[ ]` OK / Falha |
| **8** | **Modo *offline* e retorno ao app** | Ativar modo avião na Pessoa A, abrir a Home (somente leitura, aviso claro e ações críticas bloqueadas com *"Requer internet"*). Desativar modo avião e conferir ressincronização automática. | Leitura preservada, zero duplicidade, estado claro (`R9`) | `[ ]` OK / Falha |
| **9** | **Temas (`Sistema`/`Claro`/`Escuro`) e LGPD** | Alternar entre `Claro` e `Escuro` (e recarregar para validar zero *FOUC*); em `/privacidade`, pedir aos participantes para explicar a diferença entre **Exportar JSON**, **Encerrar vínculo** e **Excluir conta**. | **`100%`** distinguem as 3 ações; zero erro visual nos 2 temas | `[ ]` OK / Falha |

---

## 3. Teste Físico Obrigatório — QR no Tema Escuro e Brilho Baixo

Execute este teste em **quarto escuro / baixa luminosidade** com o aparelho exibindo o **Tema Escuro** ativado:

- [ ] **Contraste preservado:** o QR permanece **`#000000` sobre `#FFFFFF` puro** com *quiet zone* visível `≥ 16 px` mesmo com a interface escura.
- [ ] **Brilho 25–30% (Android → iOS):** leitura bem-sucedida em até 2 tentativas (distância ~15–25 cm).
- [ ] **Brilho 25–30% (iOS → Android):** leitura bem-sucedida em até 2 tentativas (distância ~15–25 cm).
- [ ] **Rotação `20 s`:** timer visual `<progress max="20">` suave, sem tremor lateral (`tabular-nums`), e leitura próxima do segundo `19→20` funciona sem erro (*grace* de `5 s` invisível).
- [ ] **Ambiente iluminado / reflexo:** ângulo inclinado com luz ambiente normal; verificar se a dica *"Aumente o brilho se o leitor tiver dificuldade"* ajuda.
- [ ] **Instalação PWA:** instalar na tela inicial no **Android** (*Adicionar à tela inicial*) e no **iOS** (*Compartilhar → Adicionar à Tela de Início*) e confirmar abertura `standalone` com ícone correto.

---

## 4. Questionário SUS Oficial (*System Usability Scale*)

Cada participante responde individualmente de **`1` (Discordo totalmente)** a **`5` (Concordo totalmente)**:

| # | Afirmação | Pessoa A (1–5) | Pessoa B (1–5) |
| :---: | :--- | :---: | :---: |
| **1** | Acho que eu gostaria de usar este app com frequência. | ___ | ___ |
| **2** | Achei o app desnecessariamente complexo. | ___ | ___ |
| **3** | Achei o app fácil de usar. | ___ | ___ |
| **4** | Acho que precisaria de ajuda de alguém técnico para conseguir usar o app. | ___ | ___ |
| **5** | Achei que as várias funções do app estão bem integradas. | ___ | ___ |
| **6** | Achei que havia muita inconsistência neste app. | ___ | ___ |
| **7** | Imagino que a maioria das pessoas aprenderia a usar este app muito rapidamente. | ___ | ___ |
| **8** | Achei o app muito trabalhoso / confuso de usar. | ___ | ___ |
| **9** | Me senti muito confiante ao usar o app. | ___ | ___ |
| **10** | Precisei aprender várias coisas antes de conseguir usar o app. | ___ | ___ |

### Fórmula de Cálculo (por participante)
- Itens **ímpares** (1, 3, 5, 7, 9): **`nota - 1`**
- Itens **pares** (2, 4, 6, 8, 10): **`5 - nota`**
- **Pontuação SUS:** `(soma das 10 contribuições) × 2,5` → escala `0` a `100`.
- **Critério de aprovação:** **média da dupla `SUS ≥ 75`**.

---

## 5. Registro de Achados e Ajustes

| ID | Severidade (`Crítico`/`Alto`/`Médio`/`Baixo`) | Dispositivo / SO / Navegador | Tema | Cenário | Descrição objetiva (sem dados sensíveis) | Ação / Status |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: |
| `H-01` | — | — | — | — | *(preencher durante a sessão)* | — |
| `H-02` | — | — | — | — | *(preencher durante a sessão)* | — |

### Critério de Saída da Fase 15 (`MVP-20`)
- [ ] Todos os 9 cenários concluídos dentro das metas.
- [ ] Leitura física de QR aprovada nos **2 temas** (incluindo brilho 25–30% em quarto escuro).
- [ ] **SUS médio `≥ 75`**.
- [ ] **`0` bugs críticos** abertos (após correção, reexecutar testes afetados e atualizar `MVP_ROADMAP.md` para `Concluído`).
