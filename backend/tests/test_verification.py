import re

import pytest

from backend.core.config import get_settings
from backend.tests.conftest import SIGNUP


@pytest.fixture(autouse=True)
def verification_required(monkeypatch):
    monkeypatch.setattr(get_settings(), "require_email_verification", True)


def _link(caplog):
    return re.findall(r"verify-email\?token=([\w-]+)", caplog.text)[-1]


def test_signup_does_not_sign_in(client):
    r = client.post("/api/auth/signup", json=SIGNUP)
    assert r.status_code == 201 and r.json()["verification_required"] is True and r.json()["user"] is None
    assert "mp_session" not in r.cookies
    assert client.get("/api/auth/me").status_code == 401


def test_cannot_sign_in_until_verified_then_can(client, caplog):
    with caplog.at_level("WARNING"):
        client.post("/api/auth/signup", json=SIGNUP)
    creds = {"email": SIGNUP["email"], "password": SIGNUP["password"]}

    blocked = client.post("/api/auth/signin", json=creds)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "email_not_verified"
    # wrong password must NOT reveal the account exists / is unverified
    assert client.post("/api/auth/signin", json={**creds, "password": "Wrong1234"}).status_code == 401

    assert client.post("/api/auth/verify-email", json={"token": _link(caplog)}).status_code == 200
    ok = client.post("/api/auth/signin", json=creds)
    assert ok.status_code == 200 and ok.json()["email_verified"] is True
    assert client.get("/api/auth/me").status_code == 200


def test_resend_verification_issues_working_new_link(client, caplog):
    with caplog.at_level("WARNING"):
        client.post("/api/auth/signup", json=SIGNUP)
        first = _link(caplog)
        assert client.post("/api/auth/resend-verification", json={"email": SIGNUP["email"]}).status_code == 200
        second = _link(caplog)
    assert first != second
    assert client.post("/api/auth/verify-email", json={"token": first}).status_code == 400  # old link revoked
    assert client.post("/api/auth/verify-email", json={"token": second}).status_code == 200


def test_resend_is_silent_for_unknown_email(client):
    r = client.post("/api/auth/resend-verification", json={"email": "ghost@example.com"})
    assert r.status_code == 200


def test_existing_session_of_unverified_user_is_blocked(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "require_email_verification", False)
    client.post("/api/auth/signup", json=SIGNUP)  # signed in while the rule was off
    monkeypatch.setattr(get_settings(), "require_email_verification", True)
    r = client.get("/api/analyses")
    assert r.status_code == 403 and r.json()["error"]["code"] == "email_not_verified"
