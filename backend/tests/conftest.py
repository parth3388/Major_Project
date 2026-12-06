import os

import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"  # set before the app is imported
os.environ["ENVIRONMENT"] = "test"
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "false"  # individual tests switch it on
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production-0123456789"

import pytest
from fastapi.testclient import TestClient

from backend.core.rate_limit import reset_rate_limits
from backend.db import session as db_session
from backend.main import app

@pytest.fixture(autouse=True)
def fresh_db():
    from backend import models  # noqa: F401

    db_session.Base.metadata.drop_all(db_session.engine)
    db_session.Base.metadata.create_all(db_session.engine)
    reset_rate_limits()
    yield


@pytest.fixture
def client():
    with TestClient(app, headers={"X-Requested-With": "MindPulse"}) as c:
        yield c


SIGNUP = {
    "full_name": "Test User",
    "email": "test@example.com",
    "password": "Passw0rdOK",
    "accept_terms": True,
}


@pytest.fixture
def signed_in(client):
    assert client.post("/api/auth/signup", json=SIGNUP).status_code == 201
    return client
