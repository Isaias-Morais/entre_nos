# User Stories e Critérios de Aceitação — Entre Nós

> **Fase de origem:** Fase 2 — *Levantamento de Requisitos Funcionais* (atualizada com as decisões consolidadas até a Fase 7).
> **Nota didática:** Uma *User Story* segue o formato **"Como [persona], quero [ação], para [valor]"**. Os critérios de aceitação usam **Dado / Quando / Então** (Gherkin simplificado) porque transformam promessas de produto em **cenários diretamente testáveis** no `pytest`, `vitest` e na homologação manual.

---

## Catálogo (`US-01` a `US-12`)

### US-01 — Cadastro e autenticação individual
- **História:** Como pessoa em relacionamento à distância, quero criar minha conta individual e entrar com segurança, para ter um espaço privado e com autoria própria.
- **Rastreabilidade:** `RF-01`, `RF-02`, `RF-03`, `RF-27` · `RN-14` · `R7`, `R10`.
- **Critérios de Aceitação:**
  - *Dado* e-mail inédito, senha entre `10` e `128` caracteres, `display_name` (até `30` chars) e aceite explícito de privacidade/termos, *quando* envio o cadastro, *então* minha conta é criada e sou autenticado com cookie seguro.
  - *Dado* credenciais inválidas no login, *quando* envio o formulário, *então* recebo erro genérico sem revelar se o e-mail existe.
  - *Dado* que estou autenticado e aciono Logout, *quando* confirmo, *então* minha sessão é revogada no banco e os dados privados em memória/cache/SW são limpos.

### US-02 — Gerar link de convite exclusivo (24 h)
- **História:** Como usuária sem vínculo ativo, quero gerar um link de convite válido por `24 h`, para conectar exclusivamente a conta do meu parceiro.
- **Rastreabilidade:** `RF-05`, `RF-06` · `RN-01`, `RN-02` · `R7`, `R10`.
- **Critérios de Aceitação:**
  - *Dado* que não tenho vínculo ativo, *quando* gero um convite, *então* recebo exclusivamente um link longo no formato `/convite#<token>` com validade de `24 h` (sem código curto de convite).
  - *Dado* que já tenho um convite pendente e gero um novo, *quando* o novo é criado, *então* o anterior deixa de funcionar imediatamente.
  - *Dado* que cancelo o convite pendente, *quando* alguém tenta abri-lo depois, *então* o convite é tratado como inválido.

### US-03 — Prévia de consentimento e aceite do vínculo
- **História:** Como parceiro convidado, quero ver quem me convidou e consentir antes de aceitar o vínculo, para não ser conectado sem querer.
- **Rastreabilidade:** `RF-07`, `RF-08`, `RF-09` · `RN-01`, `RN-02` · `R7`, `R8`, `R10`.
- **Critérios de Aceitação:**
  - *Dado* um link válido e eu autenticado sem vínculo ativo, *quando* abro `/convite#<token>`, *então* a interface limpa o `#token` da barra de endereço (`replaceState`), consulta `POST /api/v1/invites/preview` e exibe a prévia de consentimento **sem e-mail nem IDs internos** de quem convidou.
  - *Dado* que aceito o convite, *quando* o servidor conclui a transação atômica, *então* o vínculo `ACTIVE` é criado com exatamente 2 membros e o convite é invalidado.
  - *Dado* link expirado, usado, cancelado, auto-convite ou conta já vinculada, *quando* tento aceitar, *então* recebo erro genérico amigável sem expor dados de terceiros.

### US-04 — Definir, editar ou cancelar a próxima data
- **História:** Como membro da dupla, quero definir, editar ou cancelar a próxima data planejada, para acompanharmos juntos a espera mesmo se os planos mudarem.
- **Rastreabilidade:** `RF-10`, `RF-11`, `RF-12`, `RF-13` · `RN-03`, `RN-04`, `RN-06` · `R1`, `R2`, `R3`, `R5`, `R7`.
- **Critérios de Aceitação:**
  - *Dado* vínculo ativo, *quando* defino ou altero a data com a `version` atual, *então* ambos veem a nova contagem e quem fez a última alteração (`updated_by`).
  - *Dado* que meu parceiro alterou a data antes de mim, *quando* envio uma edição com `version` desatualizada, *então* o servidor recusa (`409`) e a interface pede para revisar a versão mais recente antes de salvar.
  - *Dado* que a data planejada passou sem confirmação mútua, *quando* abro a tela principal, *então* vejo *"A data chegou — esperando vocês"* sem zerar nem registrar encontro automaticamente.

### US-05 — Estado inicial acolhedor sem histórico
- **História:** Como casal que acabou de se conectar, quero ver uma tela inicial acolhedora mesmo sem encontros anteriores, para entender o estado real sem ruído.
- **Rastreabilidade:** `RF-14` · `RN-11` · `R5`, `R6`.
- **Critérios de Aceitação:**
  - *Dado* vínculo ativo sem nenhum reencontro confirmado, *quando* acesso a tela principal, *então* vejo *"Aguardando o 1º reencontro"* sem opção de inserir data histórica manual.

### US-06 — Diferença de fuso horário
- **História:** Como casal em fusos diferentes, quero ver a contagem no meu horário (e opcionalmente no do meu parceiro), para não haver confusão de horários.
- **Rastreabilidade:** `RF-04`, `RF-12` · `RN-03`, `RN-05` · `R2`, `R3`.
- **Critérios de Aceitação:**
  - *Dado* que meu parceiro salvou o fuso IANA no perfil e estamos em fusos diferentes, *quando* consulto o próximo encontro, *então* vejo meu horário local convertido do UTC do servidor e a referência opcional do fuso dele.
  - *Dado* que meu parceiro não informou fuso horário, *quando* consulto a tela principal, *então* apenas meu horário local é exibido.

### US-07 — Iniciar sessão de reencontro (QR dinâmico + código curto)
- **História:** Como membro que encontrou o parceiro, quero iniciar uma sessão de reencontro (com ou sem data marcada) e mostrar o QR dinâmico ou código curto, para confirmarmos juntos que estamos lado a lado.
- **Rastreabilidade:** `RF-16`, `RF-17`, `RF-20`, `RF-21` · `RN-07`, `RN-09` · `R2`, `R5`, `R9`.
- **Critérios de Aceitação:**
  - *Dado* vínculo ativo, *quando* inicio o reencontro, *então* o app exibe QR Code (`#000000` sobre `#FFFFFF` mesmo no tema escuro!) rotacionando a cada `20 s` (`+ 5 s` *grace* invisível) e código curto `XXXX-XXXX` (`3 min`), atualizando status via polling de `2,5–3 s` apenas enquanto a aba está visível.
  - *Dado* que não há próxima data planejada, *quando* inicio a sessão, *então* o fluxo funciona normalmente como reencontro surpresa.
  - *Dado* que recarrego a página (`F5`) durante a sessão, *quando* o app volta, *então* o QR dinâmico continua ativo e o código curto anterior não é recuperado de storage (mantido só em memória), permitindo gerar novo código em 1 toque.
  - *Dado* que clico em Cancelar, *quando* toco **1 única vez**, *então* a sessão é encerrada imediatamente sem registrar encontro.

### US-08 — Confirmar presença mútua e regra das 48 h
- **História:** Como parceiro presente no encontro, quero ler o QR dinâmico (ou digitar o código curto) e confirmar, para registrarmos juntos nosso reencontro.
- **Rastreabilidade:** `RF-15`, `RF-18`, `RF-19`, `RF-22` · `RN-07`, `RN-08`, `RN-09`, `RN-10` · `R1`, `R2`, `R3`, `R4`, `R5`, `R7`, `R8`.
- **Critérios de Aceitação:**
  - *Dado* sessão aberta válida e eu sendo a **outra conta distinta** do vínculo, *quando* confirmo com QR ou código válido, *então* o servidor registra **1 único** encontro em `reunions`, zera *"0 dias desde o último encontro"* e exibe ***"Reencontro hoje!"*** por `< 24 h` UTC.
  - *Dado* que havia uma próxima data planejada **`≤ 48 h`** (ou já passada), *quando* confirmamos, *então* a data é limpa automaticamente e a celebração informa isso.
  - *Dado* que havia uma próxima data planejada **`> 48 h`** (viagem futura), *quando* confirmamos, *então* a data é **preservada** e a celebração avisa que ela foi mantida.
  - *Dado* que eu mesmo iniciei a sessão, *quando* tento confirmá-la, *então* o servidor recusa.
  - *Dado* `5` tentativas inválidas de código curto na mesma sessão, *quando* ocorre o 5º erro, *então* a sessão é bloqueada (`MAX_ATTEMPTS`), mesmo após restart do container.

### US-09 — Transparência offline e segurança contra duplicação
- **História:** Como usuário em área com sinal instável, quero saber se estou *offline*/sincronizando e repetir uma ação com segurança, para confiar no app sem duplicar encontros.
- **Rastreabilidade:** `RF-24`, `RF-25`, `RF-26` · `RN-12`, `RN-14` · `R2`, `R8`, `R9`.
- **Critérios de Aceitação:**
  - *Dado* ausência de conexão, *quando* abro o app, *então* vejo status *offline* com último estado salvo em modo **somente leitura** e ações críticas bloqueadas.
  - *Dado* servidor acordando (*cold start*), *quando* a resposta passa de `3 s`, *então* vejo aviso calmo até o timeout de `45 s`.
  - *Dado* clique duplo ou retentativa após queda de rede na confirmação (`Idempotency-Key`), *quando* o servidor processa, *então* no máximo **1** registro é criado.

### US-10 — Histórico cronológico e *"Vínculos anteriores"*
- **História:** Como membro do casal, quero consultar nosso histórico cronológico de reencontros (e eventuais vínculos já encerrados), para relembrar quando nos vimos.
- **Rastreabilidade:** `RF-22`, `RF-23` · `RN-12`, `RN-13` · `R6`, `R9`.
- **Critérios de Aceitação:**
  - *Dado* que há encontros confirmados, *quando* abro `/historico`, *então* vejo os registros em ordem cronológica (data UTC convertida ao fuso local e selo *Planejado* ou *Surpresa*), sem opção de editar ou apagar durante vínculo ativo.
  - *Dado* que já tive vínculo encerrado antes do atual, *quando* acesso `/vinculos-anteriores`, *então* consulto o histórico anterior em modo **somente leitura** (exibindo *"Parceiro anterior"* se a outra conta foi excluída).

### US-11 — Encerrar vínculo sem apagar a conta
- **História:** Como usuário que encerrou o relacionamento, quero encerrar o vínculo sem apagar minha conta, para preservar minha privacidade futura.
- **Rastreabilidade:** `RF-28` · `RN-13` · `R6`, `R7`, `R10`.
- **Critérios de Aceitação:**
  - *Dado* vínculo ativo, *quando* concluo a confirmação em **2 passos** para encerrar o vínculo, *então* eventual sessão aberta é cancelada, não há mais compartilhamento futuro, ambas as contas seguem ativas e o histórico anterior passa para *"Vínculos anteriores"* em somente leitura.

### US-12 — Exportar dados (JSON) e excluir conta (LGPD)
- **História:** Como titular de dados (LGPD), quero exportar meus dados em JSON e poder excluir minha conta com transparência, para exercer pleno controle sobre minha privacidade.
- **Rastreabilidade:** `RF-29`, `RF-30` · `RN-13`, `RN-14` · `R6`, `R7`, `R10`.
- **Critérios de Aceitação:**
  - *Dado* que solicito exportação em `/privacidade`, *quando* confirmo, *então* baixo um arquivo JSON contendo meus dados pessoais e marcos compartilhados, **sem** hashes, tokens internos ou e-mail/PII privada do parceiro.
  - *Dado* que excluo minha conta em **2 passos** (informando senha atual) enquanto meu parceiro mantém a dele, *quando* confirmo, *então* meus dados pessoais são anonimizados irreversivelmente e o parceiro vê apenas datas como *"Parceiro anterior"*.
  - *Dado* que ambas as contas do vínculo forem excluídas, *quando* a segunda exclusão concluir, *então* todos os dados e registros da dupla sofrem *hard delete* completo (com sobrescrita dos backups criptografados em até `14 dias`).
