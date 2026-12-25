"""Esquemas Pydantic de entrada e saída do módulo de reencontros."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ReunionSessionStartResponse(BaseModel):
    """Resposta de abertura (201) ou reaproveitamento (200) de sessão de reencontro."""

    session_id: UUID
    pair_id: UUID
    status: str
    role: Literal["initiator", "responder"]
    expires_at_utc: datetime
    qr_payload: str | None = None
    qr_visual_expires_at_utc: datetime | None = None
    short_code: str | None = None
    attempts_remaining: int
    server_now_utc: datetime
    already_open: bool = False


class ReunionSessionStatusResponse(BaseModel):
    """Resposta de polling da sessão de reencontro (nunca expõe `short_code`)."""

    session_id: UUID
    pair_id: UUID
    status: str
    close_reason: str | None = None
    role: Literal["initiator", "responder"]
    expires_at_utc: datetime
    closed_at_utc: datetime | None = None
    qr_payload: str | None = None
    qr_visual_expires_at_utc: datetime | None = None
    attempts_remaining: int
    server_now_utc: datetime


class ReunionConfirmRequest(BaseModel):
    """Payload de confirmação bilateral via QR Code ou código curto."""

    evidence_type: Literal["qr_token", "short_code"]
    payload: str = Field(min_length=1, max_length=256)


class ReunionConfirmResponse(BaseModel):
    """Resposta de confirmação bilateral bem-sucedida."""

    session_id: UUID
    status: str
    reunion_id: UUID
    confirmed_at_utc: datetime
    origin_type: Literal["PLANNED", "SURPRISE"]
    next_meeting_cleared: bool
    preserved_next_meeting_at_utc: datetime | None = None
    server_now_utc: datetime


class ReunionCancelResponse(BaseModel):
    """Resposta de cancelamento em 1 toque da sessão."""

    session_id: UUID
    status: str
    close_reason: str | None = None
    closed_at_utc: datetime | None = None
    server_now_utc: datetime


class ReunionItemResponse(BaseModel):
    """Item do histórico append-only de reencontros (zero PII)."""

    reunion_id: UUID
    confirmed_at_utc: datetime
    origin_type: Literal["PLANNED", "SURPRISE"]
    planned_for_snapshot_utc: datetime | None = None
    planned_tz_snapshot: str | None = None


class ReunionListResponse(BaseModel):
    """Página do histórico de reencontros de um vínculo."""

    pair_id: UUID
    items: list[ReunionItemResponse]
    page: int
    limit: int
    total: int
    has_more: bool
    server_now_utc: datetime
