# ADR-020 — Carinhos efêmeros via Web Push (VAPID, zero mensagens no Supabase)

- **Status:** Aceito (`v1.1.0-affection-push`)
- **Contexto:** Com o MVP em produção no Render + Supabase (`500 MB` gratuitos), surgiu o desejo de permitir que o casal mande recadinhos fofos com notificação no celular (Android e iPhone PWA) **sem consumir o armazenamento do Supabase** e preservando o orçamento **R$ 0,00/mês**, a CSP estrita (`connect-src 'self'`) e a Regra 10 (privacidade e consentimento).
- **Alternativas avaliadas:**
  1. **Chat persistido no PostgreSQL + polling:** consome espaço, transforma o app minimalista em clone de mensageiro e gera ruído de moderação/retenção.
  2. **Firebase Cloud Messaging (FCM SDK) / OneSignal pago:** adiciona SDK proprietário de nuvem e dependência externa desnecessária.
  3. **Web Push API + VAPID (`pywebpush`) em modo *fire-and-forget* + cache local efêmero:** gratuito, nativo em Android e iOS 16.4+ (PWA na Tela de Início), zero armazenamento de texto no banco.
- **Decisão:**
  - Persistir **apenas `push_subscriptions`** (`~0,5 KB` por aparelho, teto de **5 dispositivos** por usuário, `ON DELETE CASCADE` em `users.id`, migração reversível `0002_push_subscriptions`).
  - **Nunca gravar o texto das mensagens** no PostgreSQL nem em logs estruturados; o envio HTTPS (`POST /api/v1/affection/send`) ocorre **100% fora do pool de conexões** através do protocolo desacoplado `PushSender` (`WebPushSender` via `pywebpush`).
  - Validar endpoints com **allowlist oficial HTTPS** (anti-SSRF, bloqueio de IPs literais/loopback/portas não-443) e remover automaticamente endpoints que retornem `404`/`410 Gone`.
  - No cliente, usar `public/sw-push.js` (via `importScripts` do Workbox) para exibir a notificação (respeitando **modo discreto na tela de bloqueio**) e guardar **somente o último carinho** em `caches.open('entre-nos-last-note')`, automaticamente purgado pelo `sw-purge.js` no logout ou exclusão de conta.
  - Exigir *opt-in* explícito em `/privacidade` (com orientação específica para iPhone em modo *standalone*) e aplicar *rate limit* (`6/min` por usuário).
- **Consequências:**
  - **Positivas:** custo zero, `< 100 KB` no Supabase mesmo com dezenas de casais, notificações chegam mesmo com o Render hibernando (quem entrega é FCM/APNs), CSP estrita mantida intacta e privacidade preservada.
  - **Trade-offs aceitos:** mensagens efêmeras não têm histórico nem garantia de reentrega caso o dispositivo fique offline além do TTL (`24 h`) ou sem push ativado; no iOS, o usuário precisa instalar o PWA na Tela de Início e aceitar a permissão manualmente.
