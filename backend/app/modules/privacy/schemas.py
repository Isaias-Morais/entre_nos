"""Esquemas Pydantic de privacidade, exportação JSON (allowlist) e exclusão de conta."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ExportAccount(BaseModel):
    """Dados do próprio titular incluídos na exportação JSON (`SECURITY.md` §6.3)."""

    email: str
    display_name: str
    timezone_iana: str | None = None
    created_at_utc: datetime
    terms_accepted_at_utc: datetime
    privacy_accepted_at_utc: datetime
    privacy_policy_version: str


class ExportPartnerSummary(BaseModel):
    """Resumo seguro do parceiro (zero e-mail, zero consentimentos, zero outros vínculos)."""

    display_name: str
    is_anonymized: bool
    timezone_iana: str | None = None


class ExportPlannedMeeting(BaseModel):
    """Próxima data planejada (incluída apenas se `ACTIVE` e atualizada pelo próprio titular)."""

    scheduled_for_utc: datetime | None = None
    timezone_iana: str | None = None
    version: int
    updated_at_utc: datetime


class ExportReunion(BaseModel):
    """Marco append-only de reencontro (zero PII)."""

    reunion_id: UUID
    confirmed_at_utc: datetime
    origin_type: Literal["PLANNED", "SURPRISE"]
    planned_for_snapshot_utc: datetime | None = None
    planned_tz_snapshot: str | None = None


class ExportPair(BaseModel):
    """Vínculo pertencente ao titular na exportação JSON."""

    pair_id: UUID
    status: str
    created_at_utc: datetime
    ended_at_utc: datetime | None = None
    partner_summary: ExportPartnerSummary
    planned_meeting: ExportPlannedMeeting | None = None
    reunions: list[ExportReunion]


class PrivacyExportResponse(BaseModel):
    """Envelope completo de portabilidade JSON (`RFP-03`)."""

    exported_at_utc: datetime
    format_version: str = "1.0"
    account: ExportAccount
    pairs: list[ExportPair]


class DeleteAccountRequest(BaseModel):
    """Requisição de exclusão irreversível de conta exigindo reautenticação."""

    current_password: str = Field(min_length=1, max_length=256)
    confirm_irreversible: Literal[True]
