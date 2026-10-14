import datetime as dt
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError

from app.config import Settings
from app.db import Base, make_engine
from app.enums import EmotionLabel, Modality
from app.models import AnalysisSession, EmotionEvent, User
from app.timeutil import utcnow

BACKEND = Path(__file__).resolve().parents[1]


def _user(db, email="u@example.com"):
    u = User(display_name="U", email=email, password_hash="x")
    db.add(u)
    db.commit()
    return u


def _session(db, user):
    s = AnalysisSession(user_id=user.id, retention_until=utcnow() + dt.timedelta(days=1))
    db.add(s)
    db.commit()
    return s


def test_migration_matches_models_and_downgrades(tmp_path):
    url = f"sqlite:///{tmp_path / 'mig.db'}"
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(cfg, "head")

    engine = make_engine(url)
    insp = inspect(engine)
    assert set(Base.metadata.tables) | {"alembic_version"} == set(insp.get_table_names())
    for name, table in Base.metadata.tables.items():
        assert {c["name"] for c in insp.get_columns(name)} == set(table.columns.keys())

    command.downgrade(cfg, "base")
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()


def test_event_cascade_and_foreign_key(db):
    s = _session(db, _user(db))
    db.add(
        EmotionEvent(
            session_id=s.id,
            timestamp=utcnow(),
            modality=Modality.AUDIO,
            label=EmotionLabel.UNCERTAIN,
            confidence=None,
        )
    )
    db.commit()
    db.delete(s)
    db.commit()
    assert db.scalars(select(EmotionEvent)).all() == []

    with pytest.raises(IntegrityError):
        db.add(
            EmotionEvent(
                session_id=uuid.uuid4(),
                timestamp=utcnow(),
                modality=Modality.AUDIO,
                label=EmotionLabel.HAPPY,
            )
        )
        db.commit()
    db.rollback()


def test_confidence_range_and_unique_email(db):
    u = _user(db)
    s = _session(db, u)
    with pytest.raises(IntegrityError):
        db.add(
            EmotionEvent(
                session_id=s.id,
                timestamp=utcnow(),
                modality=Modality.VISUAL,
                label=EmotionLabel.SAD,
                confidence=1.5,
            )
        )
        db.commit()
    db.rollback()
    with pytest.raises(IntegrityError):
        _user(db)  # same email
    db.rollback()


def test_timestamps_are_utc_aware_and_naive_refused(db):
    u = _user(db)
    db.expire_all()
    created = db.get(User, u.id).created_at
    assert created.utcoffset() == dt.timedelta(0)
    with pytest.raises(Exception):
        db.add(AnalysisSession(user_id=u.id, retention_until=dt.datetime(2026, 1, 1)))
        db.commit()
    db.rollback()


def test_production_requires_strong_secret():
    with pytest.raises(ValueError):
        Settings(_env_file=None, environment="production", secret_key="")
    with pytest.raises(ValueError):
        Settings(_env_file=None, environment="production", secret_key="short")
    ok = Settings(_env_file=None, environment="production", secret_key="k" * 40)
    assert ok.secret_key == "k" * 40
    dev = Settings(_env_file=None, environment="development", secret_key="")
    assert len(dev.secret_key) >= 32  # ephemeral random key, not hardcoded
