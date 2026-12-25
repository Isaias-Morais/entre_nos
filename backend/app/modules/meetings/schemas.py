"""Schemas Pydantic do módulo `meetings` (próximo encontro e resumo da Home)."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PutPlannedMeetingRequest(BaseModel):
    """Payload de criação/atualização otimista da próxima data planejada."""

    model_config = ConfigDict(extra="forbid")

    scheduled_for_local: str = Field(min_length=10, max_length=64)
    timezone_iana: str = Field(min_length=1, max_length=64)
    version: int = Field(ge=0)


class DeletePlannedMeetingRequest(BaseModel):
    """Payload opcional para limpeza da próxima data com controle otimista."""

    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)


class PlannedMeetingResponse(BaseModel):
    """Estado atual da próxima data planejada."""

    pair_id: UUID
    scheduled_for_utc: datetime | None
    timezone_iana: str | None
    version: int
    updated_by_self: bool | None
    updated_by_label: str | None
    updated_at_utc: datetime
    server_now_utc: datetime


class HomePairSummary(BaseModel):
    """Resumo seguro do vínculo ativo."""

    id: UUID
    status: str
    created_at_utc: datetime
    ended_at_utc: datetime | None


class HomePartnerSummary(BaseModel):
    """Resumo seguro do parceiro (zero e-mail, zero `last_seen_at`)."""

    display_name: str
    timezone_iana: str | None
    is_anonymized: bool


class HomeOpenSessionSummary(BaseModel):
    """Resumo de sessão de reencontro aberta no vínculo."""

    id: UUID
    role: Literal["initiator", "responder"]
    status: str
    expires_at_utc: datetime
    attempts_remaining: int


class HomeResponse(BaseModel):
    """Contrato consolidado de `GET /api/v1/home`."""

    server_now_utc: datetime
    state: Literal["unpaired", "active"]
    pair: HomePairSummary | None
    partner: HomePartnerSummary | None
    planned_meeting: PlannedMeetingResponse | None
    last_reunion_at_utc: datetime | None
    days_since_last: int | None
    reunion_today: bool
    is_meeting_overdue: bool
    open_reunion_session: HomeOpenSessionSummary | None
