"""Rotas HTTP síncronas do módulo de privacidade e LGPD (zero SQL, zero regra de negócio)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import (
    SESSION_COOKIE_NAME,
    check_user_and_ip_rate_limit,
    clear_session_cookie,
    get_client_ip,
    get_current_user,
    verify_origin_header,
)
from app.core.rate_limit import (
    ACCOUNT_DELETE_IP_LIMIT,
    PRIVACY_EXPORT_IP_LIMIT,
    PRIVACY_EXPORT_USER_LIMIT,
    rate_limiter,
)
from app.db.session import get_db
from app.modules.auth.models import User
from app.modules.privacy import service
from app.modules.privacy.schemas import DeleteAccountRequest, PrivacyExportResponse

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/export", response_model=PrivacyExportResponse)
def export_data(
    request: Request,
    current_user: CurrentUser,
    db: DbSession,
) -> JSONResponse:
    """Exporta os dados do titular em JSON (allowlist estrita, `attachment`, `no-store`)."""
    check_user_and_ip_rate_limit(
        request,
        current_user.id,
        PRIVACY_EXPORT_USER_LIMIT,
        PRIVACY_EXPORT_IP_LIMIT,
    )

    payload = service.export_user_data(db, user=current_user)
    return JSONResponse(
        status_code=200,
        content=payload.model_dump(mode="json"),
        headers={
            "Content-Disposition": 'attachment; filename="entre-nos-dados.json"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/delete-account", status_code=204)
def delete_account(
    body: DeleteAccountRequest,
    request: Request,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
) -> Response:
    """Exclui a conta (Alternativa D) sem usar `Depends(get_db)` durante o Argon2id."""
    verify_origin_header(request)
    rate_limiter.hit_or_raise(get_client_ip(request), ACCOUNT_DELETE_IP_LIMIT)

    service.delete_account(
        session_cookie=request.cookies.get(SESSION_COOKIE_NAME),
        csrf_header=request.headers.get("X-CSRF-Token"),
        current_password=body.current_password,
        idempotency_key=idempotency_key or "",
    )
    clear_session_cookie(response)
    response.status_code = 204
    return response
