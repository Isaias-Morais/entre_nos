"""Schemas Pydantic do módulo `affection` (Web Push + carinhos efêmeros)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PushConfigResponse(BaseModel):
    """Configuração pública Web Push (apenas chave VAPID pública)."""

    enabled: bool
    vapid_public_key: str | None = None


class PushStatusResponse(BaseModel):
    """Status resumido de notificações sem expor endpoints ou chaves."""

    enabled: bool
    current_user_devices: int
    partner_has_push: bool
    discreet_mode: bool


class PushSubscriptionRequest(BaseModel):
    """Payload enviado pelo navegador após `PushManager.subscribe()`."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str = Field(min_length=12, max_length=1024)
    p256dh: str = Field(min_length=16, max_length=160)
    auth: str = Field(min_length=8, max_length=64)
    discreet_mode: bool = False


class PushSubscriptionResponse(BaseModel):
    """Confirmação de registro da inscrição push."""

    registered: bool
    discreet_mode: bool
    device_count: int
    server_now_utc: datetime


class PushPreferencesRequest(BaseModel):
    """Preferência de privacidade na tela de bloqueio."""

    model_config = ConfigDict(extra="forbid")

    discreet_mode: bool


class PushPreferencesResponse(BaseModel):
    """Confirmação da preferência de modo discreto."""

    discreet_mode: bool
    device_count: int
    server_now_utc: datetime


class PushUnsubscribeRequest(BaseModel):
    """Remoção opcional de um endpoint específico; vazio remove todos do usuário."""

    model_config = ConfigDict(extra="forbid")

    endpoint: str | None = Field(default=None, min_length=12, max_length=1024)


class SendAffectionRequest(BaseModel):
    """Recadinho efêmero (texto puro, máx. 140 chars; nunca salvo no banco)."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=140)


class SendAffectionResponse(BaseModel):
    """Resultado do disparo efêmero via Web Push."""

    sent: bool
    partner_has_push: bool
    delivered_devices: int
    stale_removed: int
    server_now_utc: datetime
