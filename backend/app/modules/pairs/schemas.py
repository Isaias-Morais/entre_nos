"""Schemas Pydantic do módulo de convites e vínculos (`pairs`)."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class InviteSummary(BaseModel):
    """Resumo seguro de um convite pendente (nunca contém o token bruto)."""

    invite_id: UUID
    status: str
    created_at_utc: datetime
    expires_at_utc: datetime


class CreateInviteResponse(BaseModel):
    """Resposta da criação de convite (`invite_url` exibida apenas 1 vez)."""

    invite_id: UUID
    invite_url: str | None = None
    expires_at_utc: datetime
    server_now_utc: datetime
    token_already_issued: bool = False


class CurrentInviteResponse(BaseModel):
    """Convite `PENDING` atual do usuário (sem token)."""

    invite: InviteSummary | None
    server_now_utc: datetime


class InviteTokenRequest(BaseModel):
    """Token opaco enviado exclusivamente no corpo JSON (nunca em URL/query)."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=256)


class InvitePreviewResponse(BaseModel):
    """Prévia mínima de convite válido para usuário autenticado (zero e-mail/IDs)."""

    inviter_display_name: str
    expires_at_utc: datetime
    shares: list[str]
    server_now_utc: datetime


class AcceptInviteRequest(BaseModel):
    """Aceite explícito do convite."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=256)
    consent_accepted: bool


class AcceptInviteResponse(BaseModel):
    """Vínculo criado após aceite atômico."""

    pair_id: UUID
    status: str
    partner_display_name: str
    created_at_utc: datetime
    server_now_utc: datetime


class PreviousPairItem(BaseModel):
    """Item da lista somente leitura de vínculos anteriores."""

    pair_id: UUID
    status: str
    partner_display_name: str
    is_partner_anonymized: bool
    created_at_utc: datetime
    ended_at_utc: datetime | None
    last_reunion_at_utc: datetime | None


class PreviousPairsResponse(BaseModel):
    """Resposta paginada de vínculos anteriores."""

    items: list[PreviousPairItem]
    page: int
    limit: int
    total: int
    server_now_utc: datetime


class EndPairRequest(BaseModel):
    """Confirmação explícita para encerrar um vínculo ativo."""

    model_config = ConfigDict(extra="forbid")

    confirm: bool


class EndPairResponse(BaseModel):
    """Resultado do encerramento do vínculo."""

    pair_id: UUID
    status: str
    ended_at_utc: datetime
    server_now_utc: datetime
