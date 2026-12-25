"""Schemas Pydantic do módulo de autenticação e perfil."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    """Payload de cadastro de conta."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(max_length=512)
    display_name: str = Field(min_length=2, max_length=60)
    timezone_iana: str | None = Field(default=None, max_length=64)
    accept_terms: bool
    accept_privacy: bool
    privacy_policy_version: str = Field(min_length=1, max_length=20)


class LoginRequest(BaseModel):
    """Payload de autenticação."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=512)


class UpdateProfileRequest(BaseModel):
    """Payload parcial de atualização de perfil."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=60)
    timezone_iana: str | None = Field(default=None, max_length=64)


class UserResponse(BaseModel):
    """Dados públicos da própria conta (sem `password_hash`)."""

    id: UUID
    email: str
    display_name: str
    timezone_iana: str | None
    privacy_policy_version: str
    terms_accepted_at_utc: datetime
    privacy_accepted_at_utc: datetime
    created_at_utc: datetime


class AuthSessionResponse(BaseModel):
    """Resposta de cadastro, login e `/auth/me` com `csrf_token` derivado."""

    user: UserResponse
    csrf_token: str
    server_now_utc: datetime


class ProfileResponse(BaseModel):
    """Resposta de atualização de perfil."""

    user: UserResponse
    server_now_utc: datetime
