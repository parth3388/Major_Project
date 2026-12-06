import re
from datetime import timedelta

from backend.db.session import SessionLocal
from backend.models import AuthToken, User
from backend.core.security import utcnow
from backend.tests.conftest import SIGNUP


def test_signup_creates_user_and_hashes_password(client):
    r = client.post("/api/auth/signup", json=SIGNUP)
    assert r.status_code == 201
    body = r.json()["user"]
    assert body["email"] == "test@example.com" and "password" not in body
    assert "mp_session" in r.cookies
    with SessionLocal() as db:
        user = db.query(User).one()
        assert user.password_hash != SIGNUP["password"]
        assert user.password_hash.startswith("$2")  # bcrypt


def test_signup_validation(client):
    bad = {**SIGNUP, "password": "short", "email": "nope", "accept_terms": False}
    r = client.post("/api/auth/signup", json=bad)
    assert r.status_code == 422
    fields = {d["field"] for d in r.json()["error"]["details"]}
    assert {"password", "email", "accept_terms"} <= fields


def test_duplicate_email_case_insensitive(client):
    client.post("/api/auth/signup", json=SIGNUP)
    r = client.post("/api/auth/signup", json={**SIGNUP, "email": "TEST@Example.com"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_signin_success_and_me(client):
    client.post("/api/auth/signup", json=SIGNUP)
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401
    r = client.post("/api/auth/signin", json={"email": "test@example.com", "password": SIGNUP["password"]})
    assert r.status_code == 200
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["full_name"] == "Test User"


def test_signin_wrong_password_and_unknown_user_same_message(client):
    client.post("/api/auth/signup", json=SIGNUP)
    client.cookies.clear()
    a = client.post("/api/auth/signin", json={"email": "test@example.com", "password": "wrong-pass1"})
    b = client.post("/api/auth/signin", json={"email": "ghost@example.com", "password": "wrong-pass1"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_session_cookie_flags_and_remember_me(client):
    client.post("/api/auth/signup", json=SIGNUP)
    plain = client.post("/api/auth/signin", json={"email": "test@example.com", "password": SIGNUP["password"]})
    header = plain.headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header and "max-age" not in header
    rem = client.post(
        "/api/auth/signin",
        json={"email": "test@example.com", "password": SIGNUP["password"], "remember_me": True},
    )
    assert "max-age=2592000" in rem.headers["set-cookie"].lower()


def test_signout_clears_session(signed_in):
    assert signed_in.post("/api/auth/signout").status_code == 200
    assert signed_in.get("/api/auth/me").status_code == 401


def test_csrf_header_required(client):
    r = client.post("/api/auth/signin", json={}, headers={"X-Requested-With": ""})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"


def test_signin_rate_limited(client):
    codes = [
        client.post("/api/auth/signin", json={"email": "a@example.com", "password": "x"}).status_code
        for _ in range(12)
    ]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def _reset_token_from_logs(caplog):
    return re.search(r"reset-password\?token=([\w-]+)", caplog.text).group(1)


def test_password_reset_flow(client, caplog):
    client.post("/api/auth/signup", json=SIGNUP)
    old_cookie = client.cookies.get("mp_session")
    with caplog.at_level("WARNING"):
        r = client.post("/api/auth/forgot-password", json={"email": "test@example.com"})
    assert r.status_code == 200
    token = _reset_token_from_logs(caplog)

    with SessionLocal() as db:  # only the hash is stored
        assert all(t.token_hash != token for t in db.query(AuthToken))

    assert client.post("/api/auth/reset-password", json={"token": token, "password": "NewPassw0rd"}).status_code == 200
    # token is single-use
    assert client.post("/api/auth/reset-password", json={"token": token, "password": "Another1pass"}).status_code == 400
    # old session is revoked, old password rejected, new one works
    client.cookies.set("mp_session", old_cookie)
    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/auth/signin", json={"email": "test@example.com", "password": SIGNUP["password"]}).status_code == 401
    assert client.post("/api/auth/signin", json={"email": "test@example.com", "password": "NewPassw0rd"}).status_code == 200


def test_forgot_password_does_not_reveal_accounts(client):
    r = client.post("/api/auth/forgot-password", json={"email": "ghost@example.com"})
    assert r.status_code == 200
    assert "If an account exists" in r.json()["message"]


def test_expired_reset_token_rejected(client, caplog):
    client.post("/api/auth/signup", json=SIGNUP)
    with caplog.at_level("WARNING"):
        client.post("/api/auth/forgot-password", json={"email": "test@example.com"})
    token = _reset_token_from_logs(caplog)
    with SessionLocal() as db:
        t = db.query(AuthToken).filter_by(purpose="reset").one()
        t.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()
    r = client.post("/api/auth/reset-password", json={"token": token, "password": "NewPassw0rd"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_token"


def test_email_verification(client, caplog):
    # (rule is off in this file: signup signs in, verification still works)
    with caplog.at_level("WARNING"):
        client.post("/api/auth/signup", json=SIGNUP)
    token = re.search(r"verify-email\?token=([\w-]+)", caplog.text).group(1)
    assert client.get("/api/auth/me").json()["email_verified"] is False
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 200
    assert client.get("/api/auth/me").json()["email_verified"] is True


def test_timestamps_are_explicit_utc(signed_in):
    assert signed_in.get("/api/auth/me").json()["created_at"].endswith(("Z", "+00:00"))


def test_update_profile_persists(signed_in):
    r = signed_in.patch("/api/auth/me", json={"full_name": "  New   Name "})
    assert r.status_code == 200 and r.json()["full_name"] == "New Name"
    assert signed_in.get("/api/auth/me").json()["full_name"] == "New Name"
    assert signed_in.patch("/api/auth/me", json={"full_name": "x"}).status_code == 422


def test_profile_requires_auth(client):
    assert client.patch("/api/auth/me", json={"full_name": "Someone"}).status_code == 401


def test_change_password(signed_in):
    bad = signed_in.post("/api/auth/change-password", json={"current_password": "nope12345", "new_password": "Brand1NewPw"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "wrong_password"
    ok = signed_in.post("/api/auth/change-password", json={"current_password": SIGNUP["password"], "new_password": "Brand1NewPw"})
    assert ok.status_code == 200
    assert signed_in.get("/api/auth/me").status_code == 200  # this device stays signed in
    signed_in.cookies.clear()
    assert signed_in.post("/api/auth/signin", json={"email": SIGNUP["email"], "password": SIGNUP["password"]}).status_code == 401
    assert signed_in.post("/api/auth/signin", json={"email": SIGNUP["email"], "password": "Brand1NewPw"}).status_code == 200
