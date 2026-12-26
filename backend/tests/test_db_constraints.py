"""Testes de banco real PostgreSQL (`DB-01` a `DB-08` — `TEST_PLAN.md` §4)."""

from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import sha256_hex
from app.db.idempotency_model import IdempotencyKey
from app.db.session import SessionLocal, get_engine, server_now
from app.modules.affection.models import PushSubscription
from app.modules.auth.models import User, UserSession
from app.modules.meetings.models import PlannedMeeting
from app.modules.pairs.models import Invite, Pair, PairMember
from app.modules.reunions.models import Reunion, ReunionQrToken, ReunionSession
from tests.conftest import (
    TEST_POLICY_VERSION,
    AuthActor,
    build_client,
    make_idem_key,
    run_alembic_command,
)

EXPECTED_TABLES = {
    "users",
    "user_sessions",
    "pairs",
    "pair_members",
    "planned_meetings",
    "invites",
    "reunion_sessions",
    "reunion_qr_tokens",
    "reunions",
    "idempotency_keys",
    "push_subscriptions",
}


def _fake_argon2_hash() -> str:
    return "$".join(("", "argon2id", "v=19", "m=19456,t=2,p=1", "fakeSaltForDb", "fakeHashForDb"))


def _create_user_row(db: Session, label: str, *, email: str | None = None) -> User:
    now = server_now(db)
    user = User(
        id=uuid4(),
        email=email or f"{label.lower()}_{uuid4().hex[:6]}@example.test",
        password_hash=_fake_argon2_hash(),
        display_name=f"User {label}"[:30],
        timezone_iana="America/Sao_Paulo",
        privacy_policy_version=TEST_POLICY_VERSION,
        terms_accepted_at=now,
        privacy_accepted_at=now,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.flush()
    return user


def _create_pair_row(
    db: Session,
    status: str = "ACTIVE",
) -> Pair:
    now = server_now(db)
    pair = Pair(
        id=uuid4(),
        status=status,
        created_at=now,
        ended_at=None if status == "ACTIVE" else now,
    )
    db.add(pair)
    db.flush()
    return pair


def _create_session_row(
    db: Session,
    pair_id: UUID,
    initiator_id: UUID,
    *,
    status: str = "CHALLENGE_OPEN",
) -> ReunionSession:
    now = server_now(db)
    rs = ReunionSession(
        id=uuid4(),
        pair_id=pair_id,
        initiator_id=initiator_id,
        short_code_hmac=sha256_hex(f"sc:{uuid4()}"),
        status=status,
        failed_attempts=0,
        created_at=now,
        expires_at=now + timedelta(minutes=3),
    )
    db.add(rs)
    db.flush()
    return rs


# ---------------------------------------------------------------------------
# DB-01: Índices únicos parciais
# ---------------------------------------------------------------------------


def test_db01_partial_unique_active_pair_member_opposite_slots(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "u1")
    u2 = _create_user_row(db_session, "u2")
    u3 = _create_user_row(db_session, "u3")
    p1 = _create_pair_row(db_session, "ACTIVE")
    p2 = _create_pair_row(db_session, "ACTIVE")
    now = server_now(db_session)

    db_session.add_all(
        [
            PairMember(pair_id=p1.id, slot=1, user_id=u1.id, membership_status="ACTIVE"),
            PairMember(pair_id=p1.id, slot=2, user_id=u2.id, membership_status="ACTIVE"),
            PairMember(pair_id=p2.id, slot=1, user_id=u3.id, membership_status="ACTIVE"),
        ]
    )
    db_session.flush()

    # Mesmo u1 tentando entrar em slot oposto (slot=2) no p2 como ACTIVE deve falhar.
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PairMember(pair_id=p2.id, slot=2, user_id=u1.id, membership_status="ACTIVE")
            )
            db_session.flush()

    # Mas múltiplos vínculos ENDED para o mesmo usuário são permitidos.
    p3 = _create_pair_row(db_session, "ENDED")
    p4 = _create_pair_row(db_session, "ENDED")
    db_session.add_all(
        [
            PairMember(
                pair_id=p3.id, slot=1, user_id=u1.id, membership_status="ENDED", left_at=now
            ),
            PairMember(
                pair_id=p4.id, slot=2, user_id=u1.id, membership_status="ENDED", left_at=now
            ),
        ]
    )
    db_session.flush()


def test_db01_partial_unique_pending_invite_per_creator(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "inv")
    now = server_now(db_session)
    db_session.add(
        Invite(
            id=uuid4(),
            creator_id=u1.id,
            token_hash=sha256_hex("tok-1"),
            status="PENDING",
            created_at=now,
            expires_at=now + timedelta(hours=24),
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Invite(
                    id=uuid4(),
                    creator_id=u1.id,
                    token_hash=sha256_hex("tok-2"),
                    status="PENDING",
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
            db_session.flush()


def test_db01_partial_unique_open_session_and_reunion_uniqueness(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "s1")
    pair = _create_pair_row(db_session, "ACTIVE")
    rs = _create_session_row(db_session, pair.id, u1.id, status="CHALLENGE_OPEN")

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_session_row(db_session, pair.id, u1.id, status="CHALLENGE_OPEN")

    now = server_now(db_session)
    db_session.add(
        Reunion(
            id=uuid4(),
            pair_id=pair.id,
            reunion_session_id=rs.id,
            confirmed_at=now,
            origin_type="SURPRISE",
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Reunion(
                    id=uuid4(),
                    pair_id=pair.id,
                    reunion_session_id=rs.id,
                    confirmed_at=now,
                    origin_type="SURPRISE",
                )
            )
            db_session.flush()


def test_db01_unique_qr_sequence_and_idempotency_key(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "qr")
    pair = _create_pair_row(db_session, "ACTIVE")
    rs = _create_session_row(db_session, pair.id, u1.id)
    now = server_now(db_session)

    db_session.add(
        ReunionQrToken(
            id=uuid4(),
            reunion_session_id=rs.id,
            sequence_no=1,
            token_hmac=sha256_hex("qr-1"),
            created_at=now,
            expires_at=now + timedelta(seconds=20),
            grace_until=now + timedelta(seconds=25),
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ReunionQrToken(
                    id=uuid4(),
                    reunion_session_id=rs.id,
                    sequence_no=1,
                    token_hmac=sha256_hex("qr-2"),
                    created_at=now,
                    expires_at=now + timedelta(seconds=20),
                    grace_until=now + timedelta(seconds=25),
                )
            )
            db_session.flush()

    db_session.add(
        IdempotencyKey(
            user_id=u1.id,
            operation="test.op",
            idempotency_key="idem-1",
            request_hash=sha256_hex("req"),
            created_at=now,
            expires_at=now + timedelta(hours=48),
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                IdempotencyKey(
                    user_id=u1.id,
                    operation="test.op",
                    idempotency_key="idem-1",
                    request_hash=sha256_hex("req"),
                    created_at=now,
                    expires_at=now + timedelta(hours=48),
                )
            )
            db_session.flush()


# ---------------------------------------------------------------------------
# DB-02: CHECKs e integridade estrutural
# ---------------------------------------------------------------------------


def test_db02_pair_and_member_checks(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "chk")
    pair = _create_pair_row(db_session, "ACTIVE")
    now = server_now(db_session)

    # Anti-trio: slot=3 proibido
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PairMember(pair_id=pair.id, slot=3, user_id=u1.id, membership_status="ACTIVE")
            )
            db_session.flush()

    # Mesmo user_id em slots 1 e 2
    db_session.add(PairMember(pair_id=pair.id, slot=1, user_id=u1.id, membership_status="ACTIVE"))
    db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PairMember(pair_id=pair.id, slot=2, user_id=u1.id, membership_status="ACTIVE")
            )
            db_session.flush()

    # ANONYMIZED com user_id não-nulo proibido
    p2 = _create_pair_row(db_session, "ENDED")
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PairMember(
                    pair_id=p2.id,
                    slot=1,
                    user_id=u1.id,
                    membership_status="ANONYMIZED",
                    left_at=now,
                )
            )
            db_session.flush()

    # ACTIVE com ended_at preenchido proibido
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Pair(id=uuid4(), status="ACTIVE", created_at=now, ended_at=now))
            db_session.flush()

    # ENDED sem ended_at proibido
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(Pair(id=uuid4(), status="ENDED", created_at=now, ended_at=None))
            db_session.flush()


def test_db02_user_session_meeting_reunion_invite_checks(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "ok")
    pair = _create_pair_row(db_session, "ACTIVE")
    now = server_now(db_session)

    # email maiúsculo / com espaços
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            _create_user_row(db_session, "badmail", email=" UPPER@example.test ")

    # display_name 1 char
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            bad_u = User(
                id=uuid4(),
                email="short@example.test",
                password_hash=_fake_argon2_hash(),
                display_name="A",
                privacy_policy_version=TEST_POLICY_VERSION,
                terms_accepted_at=now,
                privacy_accepted_at=now,
            )
            db_session.add(bad_u)
            db_session.flush()

    # initiator == confirmer
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ReunionSession(
                    id=uuid4(),
                    pair_id=pair.id,
                    initiator_id=u1.id,
                    confirmer_id=u1.id,
                    short_code_hmac=sha256_hex("self"),
                    status="CHALLENGE_OPEN",
                    failed_attempts=0,
                    created_at=now,
                    expires_at=now + timedelta(minutes=3),
                )
            )
            db_session.flush()

    # failed_attempts = 6
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                ReunionSession(
                    id=uuid4(),
                    pair_id=pair.id,
                    initiator_id=u1.id,
                    short_code_hmac=sha256_hex("max"),
                    status="CANCELLED",
                    close_reason="MAX_ATTEMPTS",
                    failed_attempts=6,
                    created_at=now,
                    expires_at=now + timedelta(minutes=3),
                    closed_at=now,
                )
            )
            db_session.flush()

    # PLANNED sem snapshot
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Reunion(
                    id=uuid4(),
                    pair_id=pair.id,
                    reunion_session_id=None,
                    confirmed_at=now,
                    origin_type="PLANNED",
                    planned_for_snapshot=None,
                )
            )
            db_session.flush()

    # SURPRISE com snapshot
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Reunion(
                    id=uuid4(),
                    pair_id=pair.id,
                    reunion_session_id=None,
                    confirmed_at=now,
                    origin_type="SURPRISE",
                    planned_for_snapshot=now,
                )
            )
            db_session.flush()

    # planned_meetings.version = 0 e par NULL/NOT NULL divergente
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PlannedMeeting(
                    pair_id=pair.id,
                    scheduled_for=now,
                    timezone_iana="America/Sao_Paulo",
                    version=0,
                    updated_at=now,
                )
            )
            db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                PlannedMeeting(
                    pair_id=pair.id,
                    scheduled_for=now,
                    timezone_iana=None,
                    version=1,
                    updated_at=now,
                )
            )
            db_session.flush()

    # invite ACCEPTED sem pair_id e auto-aceite
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Invite(
                    id=uuid4(),
                    creator_id=u1.id,
                    accepted_by_id=u1.id,
                    pair_id=pair.id,
                    token_hash=sha256_hex("self-inv"),
                    status="ACCEPTED",
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
            db_session.flush()
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(
                Invite(
                    id=uuid4(),
                    creator_id=u1.id,
                    pair_id=None,
                    token_hash=sha256_hex("no-pair-inv"),
                    status="ACCEPTED",
                    created_at=now,
                    expires_at=now + timedelta(hours=24),
                )
            )
            db_session.flush()


# ---------------------------------------------------------------------------
# DB-03: Concorrência real (2 threads / 2 conexões PostgreSQL)
# ---------------------------------------------------------------------------


def test_db03_concurrent_invite_accept_only_one_wins(
    register_actor: Callable[..., AuthActor],
) -> None:
    creator = register_actor("CInv", client_ip="10.1.0.1")
    user_b = register_actor("CAccB", client_ip="10.1.0.2")
    user_c = register_actor("CAccC", client_ip="10.1.0.3")

    inv_resp = creator.client.post(
        "/api/v1/invites",
        headers=creator.headers(idempotency_key=make_idem_key()),
    )
    assert inv_resp.status_code == 201
    token = inv_resp.json()["invite_url"].split("#", 1)[1]

    def _accept(actor: AuthActor, ip: str) -> int:
        client = build_client(client_ip=ip)
        client.cookies.set("session_id", actor.session_cookie)
        try:
            resp = client.post(
                "/api/v1/invites/accept",
                json={"token": token, "consent_accepted": True},
                headers=actor.headers(idempotency_key=make_idem_key()),
            )
            return resp.status_code
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_accept, user_b, "10.1.0.12")
        f2 = pool.submit(_accept, user_c, "10.1.0.13")
        statuses = sorted([f1.result(), f2.result()])

    assert statuses[0] == 201
    assert statuses[1] in {404, 409}

    with SessionLocal() as db:
        pair_count = db.execute(text("SELECT COUNT(*) FROM pairs")).scalar_one()
        member_count = db.execute(text("SELECT COUNT(*) FROM pair_members")).scalar_one()
    assert pair_count == 1
    assert member_count == 2


def test_db03_concurrent_reunion_confirm_only_one_row(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("ConcReu")
    start_resp = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert start_resp.status_code == 201
    session_id = start_resp.json()["session_id"]
    short_code = start_resp.json()["short_code"]

    def _confirm(ip: str) -> int:
        client = build_client(client_ip=ip)
        client.cookies.set("session_id", actor_b.session_cookie)
        try:
            resp = client.post(
                f"/api/v1/reunion-sessions/{session_id}/confirm",
                json={"evidence_type": "short_code", "payload": short_code},
                headers=actor_b.headers(idempotency_key=make_idem_key()),
            )
            return resp.status_code
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_confirm, "10.2.0.1")
        f2 = pool.submit(_confirm, "10.2.0.2")
        statuses = sorted([f1.result(), f2.result()])

    assert statuses == [200, 409]
    with SessionLocal() as db:
        count = db.execute(
            text("SELECT COUNT(*) FROM reunions WHERE pair_id = :pid"),
            {"pid": pair_id},
        ).scalar_one()
    assert count == 1


def test_db03_concurrent_planned_meeting_optimistic_lock(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, _, _ = active_pair_factory("ConcMeet")
    init_resp = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": "2027-01-20T19:00:00",
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert init_resp.status_code == 200
    assert init_resp.json()["version"] == 1

    def _update(actor: AuthActor, dt_str: str, ip: str) -> tuple[int, dict]:
        client = build_client(client_ip=ip)
        client.cookies.set("session_id", actor.session_cookie)
        try:
            resp = client.put(
                "/api/v1/pairs/active/planned-meeting",
                json={
                    "scheduled_for_local": dt_str,
                    "timezone_iana": "America/Sao_Paulo",
                    "version": 1,
                },
                headers=actor.headers(idempotency_key=make_idem_key()),
            )
            return resp.status_code, resp.json()
        finally:
            client.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_update, actor_a, "2027-01-21T20:00:00", "10.3.0.1")
        f2 = pool.submit(_update, actor_b, "2027-01-22T21:00:00", "10.3.0.2")
        results = sorted([f1.result(), f2.result()], key=lambda x: x[0])

    assert results[0][0] == 200
    assert results[0][1]["version"] == 2
    assert results[1][0] == 409
    assert results[1][1]["error"]["code"] == "MEETING_VERSION_CONFLICT"
    assert results[1][1]["error"]["details"]["current_version"] == 2


# ---------------------------------------------------------------------------
# DB-04: Migrações Alembic reversíveis
# ---------------------------------------------------------------------------


def test_db04_alembic_upgrade_downgrade_upgrade(migrated_db: str) -> None:
    engine = get_engine()
    run_alembic_command("downgrade", "base", migrated_db)
    tables_after_down = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.isdisjoint(tables_after_down)

    run_alembic_command("upgrade", "head", migrated_db)
    tables_after_up = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES.issubset(tables_after_up)


# ---------------------------------------------------------------------------
# DB-05: Alternativa D (LGPD — unilateral vs. bilateral)
# ---------------------------------------------------------------------------


def test_db05_alternativa_d_unilateral_and_bilateral(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("AltD")

    # Cria histórico de 1 reencontro confirmado
    s1 = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert s1.status_code == 201
    c1 = actor_b.client.post(
        f"/api/v1/reunion-sessions/{s1.json()['session_id']}/confirm",
        json={"evidence_type": "short_code", "payload": s1.json()["short_code"]},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert c1.status_code == 200

    # Define próxima data planejada e abre uma nova sessão CHALLENGE_OPEN
    m_resp = actor_a.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": "2027-02-15T18:00:00",
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert m_resp.status_code == 200

    s2 = actor_a.client.post(
        "/api/v1/reunion-sessions",
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert s2.status_code == 201
    open_session_id = UUID(s2.json()["session_id"])

    # Exclusão unilateral da conta A
    del_a = actor_a.client.post(
        "/api/v1/privacy/delete-account",
        json={"current_password": actor_a.secret, "confirm_irreversible": True},
        headers=actor_a.headers(idempotency_key=make_idem_key()),
    )
    assert del_a.status_code == 204

    with SessionLocal() as db:
        deleted_user = db.execute(
            select(User).where(User.id == actor_a.user_id)
        ).scalar_one_or_none()
        assert deleted_user is None
        assert (
            db.execute(select(UserSession).where(UserSession.user_id == actor_a.user_id)).first()
            is None
        )
        assert (
            db.execute(
                select(IdempotencyKey).where(IdempotencyKey.user_id == actor_a.user_id)
            ).first()
            is None
        )
        assert (
            db.execute(
                select(Invite).where(
                    (Invite.creator_id == actor_a.user_id)
                    | (Invite.accepted_by_id == actor_a.user_id)
                )
            ).first()
            is None
        )

        pair = db.execute(select(Pair).where(Pair.id == pair_id)).scalar_one()
        assert pair.status == "ANONYMIZED_PARTIAL"
        assert pair.ended_at is not None

        members = db.execute(
            select(PairMember).where(PairMember.pair_id == pair_id)
        ).scalars().all()
        assert len(members) == 2
        statuses = {m.membership_status: m.user_id for m in members}
        assert statuses["ANONYMIZED"] is None
        assert statuses["ENDED"] == actor_b.user_id

        open_sess = db.execute(
            select(ReunionSession).where(ReunionSession.id == open_session_id)
        ).scalar_one()
        assert open_sess.status == "CANCELLED"
        assert open_sess.close_reason == "ACCOUNT_DELETED"
        assert (
            db.execute(
                select(ReunionQrToken).where(ReunionQrToken.reunion_session_id == open_session_id)
            ).first()
            is None
        )

        meeting = db.execute(
            select(PlannedMeeting).where(PlannedMeeting.pair_id == pair_id)
        ).scalar_one()
        assert meeting.scheduled_for is None
        assert meeting.timezone_iana is None

        reunions = db.execute(select(Reunion).where(Reunion.pair_id == pair_id)).scalars().all()
        assert len(reunions) == 1

    # Parceiro restante vê "Parceiro anterior" em /pairs/previous
    prev = actor_b.client.get("/api/v1/pairs/previous")
    assert prev.status_code == 200
    items = prev.json()["items"]
    assert len(items) == 1
    assert items[0]["partner_display_name"] == "Parceiro anterior"
    assert items[0]["is_partner_anonymized"] is True

    # Exclusão bilateral (conta B exclui) -> hard delete total em cascata
    del_b = actor_b.client.post(
        "/api/v1/privacy/delete-account",
        json={"current_password": actor_b.secret, "confirm_irreversible": True},
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert del_b.status_code == 204

    with SessionLocal() as db:
        for model in (
            User,
            UserSession,
            Pair,
            PairMember,
            PlannedMeeting,
            Invite,
            ReunionSession,
            ReunionQrToken,
            Reunion,
            IdempotencyKey,
            PushSubscription,
        ):
            remaining = db.execute(select(model)).first()
            assert remaining is None, (
                f"Tabela {model.__tablename__} deveria ter 0 linhas após exclusão bilateral"
            )


# ---------------------------------------------------------------------------
# DB-06: Limpeza temporal (30 d / 48 h / 7 d) preservando `reunions`
# ---------------------------------------------------------------------------


def test_db06_temporal_cleanup_preserves_reunions(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "cl1")
    u2 = _create_user_row(db_session, "cl2")
    pair = _create_pair_row(db_session, "ACTIVE")
    now = server_now(db_session)
    old_ts = now - timedelta(days=35)

    old_session = ReunionSession(
        id=uuid4(),
        pair_id=pair.id,
        initiator_id=u1.id,
        confirmer_id=u2.id,
        short_code_hmac=sha256_hex("old-sc"),
        status="BOTH_CONFIRMED",
        close_reason="CONFIRMED",
        failed_attempts=0,
        created_at=old_ts,
        expires_at=old_ts + timedelta(minutes=3),
        closed_at=old_ts + timedelta(minutes=1),
    )
    db_session.add(old_session)
    db_session.flush()

    reunion = Reunion(
        id=uuid4(),
        pair_id=pair.id,
        reunion_session_id=old_session.id,
        confirmed_at=old_ts + timedelta(minutes=1),
        origin_type="SURPRISE",
    )
    db_session.add(reunion)

    old_invite = Invite(
        id=uuid4(),
        creator_id=u1.id,
        token_hash=sha256_hex("old-inv"),
        status="EXPIRED",
        created_at=old_ts,
        expires_at=old_ts + timedelta(hours=24),
        resolved_at=old_ts + timedelta(hours=24),
    )
    expired_idem = IdempotencyKey(
        user_id=u1.id,
        operation="op.old",
        idempotency_key="old-key",
        request_hash=sha256_hex("h"),
        created_at=now - timedelta(hours=50),
        expires_at=now - timedelta(hours=2),
    )
    expired_user_session = UserSession(
        id=uuid4(),
        user_id=u1.id,
        token_hash=sha256_hex("old-us"),
        created_at=now - timedelta(days=25),
        expires_at=now - timedelta(days=10),
    )
    db_session.add_all([old_invite, expired_idem, expired_user_session])
    db_session.commit()

    # Executa limpeza temporal
    db_session.execute(
        text(
            "DELETE FROM reunion_sessions "
            "WHERE status <> 'CHALLENGE_OPEN' AND closed_at < NOW() - INTERVAL '30 days'"
        )
    )
    db_session.execute(
        text(
            "DELETE FROM invites "
            "WHERE status <> 'PENDING' AND resolved_at < NOW() - INTERVAL '30 days'"
        )
    )
    db_session.execute(text("DELETE FROM idempotency_keys WHERE expires_at < NOW()"))
    db_session.execute(
        text("DELETE FROM user_sessions WHERE expires_at < NOW() - INTERVAL '7 days'")
    )
    db_session.commit()
    db_session.expire_all()

    preserved = db_session.execute(select(Reunion).where(Reunion.id == reunion.id)).scalar_one()
    assert preserved.reunion_session_id is None
    assert preserved.origin_type == "SURPRISE"


# ---------------------------------------------------------------------------
# DB-07: Export JSON (allowlist / denylist estritas)
# ---------------------------------------------------------------------------


def test_db07_privacy_export_allowlist_and_denylist(
    active_pair_factory: Callable[..., tuple[AuthActor, AuthActor, UUID, str]],
) -> None:
    actor_a, actor_b, pair_id, _ = active_pair_factory("Exp")

    # Parceiro B atualiza a próxima data (não deve aparecer no export de A se só updated_by_self)
    m_b = actor_b.client.put(
        "/api/v1/pairs/active/planned-meeting",
        json={
            "scheduled_for_local": "2027-03-10T18:00:00",
            "timezone_iana": "America/Sao_Paulo",
            "version": 0,
        },
        headers=actor_b.headers(idempotency_key=make_idem_key()),
    )
    assert m_b.status_code == 200

    resp = actor_a.client.get("/api/v1/privacy/export")
    assert resp.status_code == 200
    assert "attachment" in resp.headers.get("content-disposition", "")
    assert resp.headers.get("cache-control") == "no-store"

    body = resp.json()
    assert set(body.keys()) == {"exported_at_utc", "format_version", "account", "pairs"}
    assert set(body["account"].keys()) == {
        "email",
        "display_name",
        "timezone_iana",
        "created_at_utc",
        "terms_accepted_at_utc",
        "privacy_accepted_at_utc",
        "privacy_policy_version",
    }
    assert body["pairs"][0]["pair_id"] == str(pair_id)
    assert body["pairs"][0]["planned_meeting"] is None

    raw_text = resp.text
    for forbidden in (
        "password_hash",
        "token_hash",
        "csrf_token",
        "short_code_hmac",
        "token_hmac",
        "user_sessions",
        "idempotency_keys",
        "reunion_qr_tokens",
        "failed_attempts",
        actor_b.email,
    ):
        assert forbidden not in raw_text


# ---------------------------------------------------------------------------
# DB-08: EXPLAIN das consultas principais e restore drill opcional
# ---------------------------------------------------------------------------


def test_db08_explain_core_queries(db_session: Session) -> None:
    u1 = _create_user_row(db_session, "ex1")
    u2 = _create_user_row(db_session, "ex2")
    pair = _create_pair_row(db_session, "ACTIVE")
    db_session.add_all(
        [
            PairMember(pair_id=pair.id, slot=1, user_id=u1.id, membership_status="ACTIVE"),
            PairMember(pair_id=pair.id, slot=2, user_id=u2.id, membership_status="ACTIVE"),
        ]
    )
    db_session.flush()

    queries = [
        (
            "EXPLAIN SELECT pair_id FROM pair_members "
            "WHERE user_id = :uid AND membership_status = 'ACTIVE'",
            {"uid": u1.id},
        ),
        (
            "EXPLAIN SELECT id FROM reunions "
            "WHERE pair_id = :pid ORDER BY confirmed_at DESC LIMIT 20",
            {"pid": pair.id},
        ),
        (
            "EXPLAIN SELECT id FROM idempotency_keys WHERE expires_at < NOW()",
            {},
        ),
    ]
    for sql, params in queries:
        plan_lines = db_session.execute(text(sql), params).scalars().all()
        assert len(plan_lines) > 0


def test_db08_pg_dump_available_note() -> None:
    """Valida disponibilidade de `pg_dump` no host ou no container `entre_nos_postgres`."""
    pg_dump_path = shutil.which("pg_dump")
    if pg_dump_path is not None and shutil.which("psql") is not None:
        result = subprocess.run(  # noqa: S603
            [pg_dump_path, "--version"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert "pg_dump" in result.stdout
        return

    docker_path = shutil.which("docker")
    assert docker_path is not None, "Nem pg_dump/psql nem docker estão disponíveis."
    result = subprocess.run(  # noqa: S603
        [docker_path, "exec", "entre_nos_postgres", "pg_dump", "--version"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "pg_dump" in result.stdout
    assert "16." in result.stdout
