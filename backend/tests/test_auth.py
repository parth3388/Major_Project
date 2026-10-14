import uuid
from datetime import timedelta

import jwt
from sqlalchemy import select

from app.enums import AuditAction
from app.models import AuditLog, User
from app.security import create_access_token
from app.timeutil import utcnow
from tests.conftest import PASSWORD, register

NIL = "00000000-0000-0000-0000-000000000000"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_succeeds(client):
    r = register(client)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "alice@example.com"
    assert body["role"] == "user"
    assert "password" not in body and "password_hash" not in body


def test_duplicate_registration_rejected(client):
    assert register(client).status_code == 201
    assert register(client, email="ALICE@example.com").status_code == 409


def test_register_validation(client):
    assert register(client, password="short").status_code == 422
    assert register(client, email="not-an-email").status_code == 422


def test_password_not_stored_in_plaintext(client, db):
    register(client)
    user = db.scalar(select(User))
    assert user.password_hash != PASSWORD
    assert PASSWORD not in user.password_hash
    assert user.password_hash.startswith("$argon2")


def test_login_success_and_me(client):
    register(client)
    r = client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
    )
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"
    me = client.get("/api/auth/me", headers=bearer(r.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


def test_invalid_credentials_rejected(client):
    register(client)
    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "nope-nope-nope"},
    )
    unknown = client.post(
        "/api/auth/login", json={"email": "ghost@example.com", "password": PASSWORD}
    )
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()  # no account enumeration


def test_protected_endpoints_reject_unauthenticated(client):
    calls = [
        ("get", "/api/auth/me"),
        ("post", "/api/session"),
        ("get", "/api/session"),
        ("get", f"/api/session/{NIL}"),
        ("put", f"/api/session/{NIL}/consent"),
        ("post", f"/api/session/{NIL}/start"),
        ("post", f"/api/session/{NIL}/stop"),
        ("get", f"/api/session/{NIL}/history"),
        ("delete", f"/api/session/{NIL}"),
    ]
    for method, url in calls:
        assert getattr(client, method)(url).status_code == 401, (method, url)


def test_bad_tokens_rejected(client, settings):
    now = utcnow()
    unknown_user, _ = create_access_token(uuid.uuid4(), settings)  # valid signature
    expired = jwt.encode(
        {"sub": NIL, "exp": now - timedelta(minutes=1)},
        settings.secret_key,
        algorithm="HS256",
    )
    wrong_key = jwt.encode(
        {"sub": NIL, "exp": now + timedelta(minutes=5)},
        "some-other-secret-" + "y" * 32,
        algorithm="HS256",
    )
    no_exp = jwt.encode({"sub": NIL}, settings.secret_key, algorithm="HS256")
    for bad in (unknown_user, expired, wrong_key, no_exp, "garbage"):
        r = client.get("/api/auth/me", headers=bearer(bad))
        assert r.status_code == 401, bad


def test_auth_events_audited(client, db):
    register(client)
    client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": "wrong-wrong"}
    )
    client.post(
        "/api/auth/login", json={"email": "alice@example.com", "password": PASSWORD}
    )
    actions = [
        a for a in db.scalars(select(AuditLog.action).order_by(AuditLog.occurred_at))
    ]
    assert actions == [
        AuditAction.USER_REGISTER,
        AuditAction.USER_LOGIN_FAILED,
        AuditAction.USER_LOGIN,
    ]
