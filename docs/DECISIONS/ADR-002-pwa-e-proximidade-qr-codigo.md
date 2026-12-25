# ADR-002 — Plataforma PWA pura e proximidade via QR dinâmico + código curto

- **Status:** Aceito (Fase 1)
- **Contexto:** O diferencial do **Entre Nós** é confirmar reencontros com presença física validada em Android e iOS. No entanto, o **iOS Safari (PWA)** não suporta Web Bluetooth nem Web NFC, restringe GPS em background e exige instalação na Tela de Início para Web Push (iOS 16.4+). Além disso, o proprietário definiu teto de custo **R$ 0,00/mês**.
- **Alternativas avaliadas:**
  1. **Opção A — PWA pura:** handshake universal via QR Code dinâmico + código curto + confirmação mútua (sem geolocalização no MVP).
  2. **Opção B — PWA + Capacitor (BLE nativo):** exige conta Apple Developer (~US$ 99/ano), Google Play (~US$ 25), macOS/Xcode e revisão de lojas.
  3. **Opção C — Estratégia em fases:** iniciar com Opção A no MVP, desenhando o domínio desacoplado para evoluir para Capacitor + BLE na v2 se validado.
- **Decisão:** Adotar a **Opção C**, iniciando o MVP como **PWA pura** com fluxo universal via **QR Code dinâmico + código curto digitável + confirmação mútua**, **sem geolocalização** no MVP.
- **Consequências:**
  - Custo zero de lojas e experiência igualmente justa em iPhone e Android desde o dia 1.
  - Ameaça residual assumida com transparência: PWA pura não impede 100% compartilhamento instantâneo de print/vídeo em poucos segundos (*relay*), mitigado por rotação curta do QR (20 s) e confirmação mútua consciente.
