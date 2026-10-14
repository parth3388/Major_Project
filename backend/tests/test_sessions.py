import uuid
from datetime import datetime, timedelta

from sqlalchemy import select

from app.enums import AuditAction, EmotionLabel, Modality, Role, SessionStatus
from app.models import AnalysisSession, AuditLog, EmotionEvent, User
from app.services.sessions import purge_expired
from app.timeutil import utcnow


def create(client, headers, **body):
    r = client.post("/api/session", json=body or None, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


def consent(client, headers, sid, status="granted"):
    return client.put(
        f"/api/session/{sid}/consent", json={"status": status}, headers=headers
    )


def add_events(db, sid, n=3):
    base = utcnow() - timedelta(minutes=n)
    for i in range(n):
        db.add(
            EmotionEvent(
                session_id=uuid.UUID(sid),
                timestamp=base + timedelta(minutes=i),
                modality=Modality.FUSED,
                label=EmotionLabel.HAPPY if i else EmotionLabel.UNCERTAIN,
                confidence=0.5 + i / 10,
            )
        )
    db.commit()


def audit_actions(db, sid):
    q = (
        select(AuditLog.action)
        .where(AuditLog.session_id == uuid.UUID(sid))
        .order_by(AuditLog.occurred_at)
    )
    return list(db.scalars(q))


def test_create_session(client, alice):
    s = create(client, alice)
    assert s["status"] == "created"
    assert s["consent_status"] == "pending"
    assert s["started_at"] is None
    assert s["retention_until"] > s["created_at"]


def test_retention_days_capped_and_validated(client, alice, settings):
    s = create(client, alice, retention_days=100000)
    span = datetime.fromisoformat(s["retention_until"]) - datetime.fromisoformat(
        s["created_at"]
    )
    assert span <= timedelta(days=settings.max_retention_days, seconds=5)
    bad = client.post("/api/session", json={"retention_days": 0}, headers=alice)
    assert bad.status_code == 422


def test_cannot_start_without_consent(client, alice, db):
    s = create(client, alice)
    assert client.post(f"/api/session/{s['id']}/start", headers=alice).status_code == 403
    got = client.get(f"/api/session/{s['id']}", headers=alice).json()
    assert got["status"] == "created"
    assert AuditAction.SESSION_START_DENIED in audit_actions(db, s["id"])


def test_start_after_consent(client, alice):
    s = create(client, alice)
    assert consent(client, alice, s["id"]).json()["consent_status"] == "granted"
    r = client.post(f"/api/session/{s['id']}/start", headers=alice)
    assert r.status_code == 200
    assert r.json()["status"] == "active"
    assert r.json()["started_at"] is not None


def test_consent_withdrawal_stops_active_session(client, alice, db):
    s = create(client, alice)
    consent(client, alice, s["id"])
    client.post(f"/api/session/{s['id']}/start", headers=alice)
    r = consent(client, alice, s["id"], "withdrawn")
    assert r.status_code == 200
    assert r.json()["status"] == "stopped"
    assert r.json()["consent_status"] == "withdrawn"
    assert r.json()["ended_at"] is not None
    actions = audit_actions(db, s["id"])
    assert AuditAction.CONSENT_WITHDRAWN in actions
    assert AuditAction.SESSION_STOP in actions
    # cannot silently restart or re-grant
    assert client.post(f"/api/session/{s['id']}/start", headers=alice).status_code == 403
    assert consent(client, alice, s["id"]).status_code == 409


def test_stopped_session_cannot_restart(client, alice):
    s = create(client, alice)
    consent(client, alice, s["id"])
    client.post(f"/api/session/{s['id']}/start", headers=alice)
    stopped = client.post(f"/api/session/{s['id']}/stop", headers=alice)
    assert stopped.json()["status"] == "stopped"
    assert client.post(f"/api/session/{s['id']}/start", headers=alice).status_code == 409


def test_invalid_inputs_rejected(client, alice):
    s = create(client, alice)
    assert consent(client, alice, s["id"], "pending").status_code == 422
    assert consent(client, alice, s["id"], "maybe").status_code == 422
    assert client.get("/api/session/not-a-uuid", headers=alice).status_code == 422
    assert client.get(f"/api/session/{uuid.uuid4()}", headers=alice).status_code == 404


def test_cannot_read_other_users_session(client, alice, bob, db):
    s = create(client, alice)
    assert client.get(f"/api/session/{s['id']}", headers=bob).status_code == 403
    assert client.get(f"/api/session/{s['id']}/history", headers=bob).status_code == 403
    assert AuditAction.ACCESS_DENIED in audit_actions(db, s["id"])


def test_cannot_mutate_other_users_session(client, alice, bob):
    sid = create(client, alice)["id"]
    assert consent(client, bob, sid).status_code == 403
    assert client.post(f"/api/session/{sid}/start", headers=bob).status_code == 403
    assert client.post(f"/api/session/{sid}/stop", headers=bob).status_code == 403
    assert client.delete(f"/api/session/{sid}", headers=bob).status_code == 403
    got = client.get(f"/api/session/{sid}", headers=alice).json()
    assert got["status"] == "created" and got["consent_status"] == "pending"


def test_list_returns_only_own_sessions(client, alice, bob):
    mine = [create(client, alice)["id"] for _ in range(3)]
    create(client, bob)
    r = client.get("/api/session", headers=alice).json()
    assert r["total"] == 3
    assert {i["id"] for i in r["items"]} == set(mine)
    page = client.get("/api/session?limit=2&offset=2", headers=alice).json()
    assert len(page["items"]) == 1 and page["total"] == 3
    assert client.get("/api/session?limit=0", headers=alice).status_code == 422
    assert client.get("/api/session?status=deleted", headers=alice).status_code == 422


def test_history_authorized_and_filtered(client, alice, bob, db):
    sid = create(client, alice)["id"]
    add_events(db, sid, 4)
    r = client.get(f"/api/session/{sid}/history", headers=alice).json()
    assert r["total"] == 4
    stamps = [e["timestamp"] for e in r["items"]]
    assert stamps == sorted(stamps)
    assert client.get(f"/api/session/{sid}/history", headers=bob).status_code == 403

    frm = r["items"][2]["timestamp"]
    sub = client.get(
        f"/api/session/{sid}/history", params={"from": frm}, headers=alice
    ).json()
    assert sub["total"] == 2
    reversed_range = client.get(
        f"/api/session/{sid}/history",
        params={"from": "2026-01-02T00:00:00Z", "to": "2026-01-01T00:00:00Z"},
        headers=alice,
    )
    assert reversed_range.status_code == 422
    naive = client.get(
        f"/api/session/{sid}/history",
        params={"from": "2026-01-01T00:00:00"},
        headers=alice,
    )
    assert naive.status_code == 422
    assert AuditAction.HISTORY_VIEW in audit_actions(db, sid)


def test_delete_removes_events_and_hides_session(client, alice, db):
    sid = create(client, alice)["id"]
    add_events(db, sid, 3)
    other = create(client, alice)["id"]
    add_events(db, other, 2)

    r = client.delete(f"/api/session/{sid}", headers=alice)
    assert r.status_code == 200
    assert r.json()["events_deleted"] == 3
    assert r.json()["status"] == "deleted"

    db.expire_all()
    left = db.scalars(select(EmotionEvent.session_id)).all()
    assert uuid.UUID(sid) not in left
    assert len(left) == 2  # the other session is untouched
    assert client.get(f"/api/session/{sid}", headers=alice).status_code == 404
    assert client.get(f"/api/session/{sid}/history", headers=alice).status_code == 404
    assert client.delete(f"/api/session/{sid}", headers=alice).status_code == 404
    ids = [i["id"] for i in client.get("/api/session", headers=alice).json()["items"]]
    assert sid not in ids
    assert AuditAction.SESSION_DELETE in audit_actions(db, sid)


def test_delete_active_session_ends_it(client, alice, db):
    sid = create(client, alice)["id"]
    consent(client, alice, sid)
    client.post(f"/api/session/{sid}/start", headers=alice)
    assert client.delete(f"/api/session/{sid}", headers=alice).status_code == 200
    row = db.get(AnalysisSession, uuid.UUID(sid))
    assert row.status == SessionStatus.DELETED
    assert row.ended_at is not None and row.deleted_at is not None


def test_full_lifecycle_audit_trail(client, alice, db):
    sid = create(client, alice)["id"]
    consent(client, alice, sid)
    client.post(f"/api/session/{sid}/start", headers=alice)
    client.get(f"/api/session/{sid}/history", headers=alice)
    client.post(f"/api/session/{sid}/stop", headers=alice)
    client.delete(f"/api/session/{sid}", headers=alice)
    assert audit_actions(db, sid) == [
        AuditAction.SESSION_CREATE,
        AuditAction.CONSENT_GRANTED,
        AuditAction.SESSION_START,
        AuditAction.HISTORY_VIEW,
        AuditAction.SESSION_STOP,
        AuditAction.SESSION_DELETE,
    ]


def test_admin_can_read_but_not_mutate(client, alice, bob, db):
    sid = create(client, alice)["id"]
    add_events(db, sid, 2)
    admin = db.scalar(select(User).where(User.email == "bob@example.com"))
    admin.role = Role.ADMIN
    db.commit()

    assert client.get(f"/api/session/{sid}", headers=bob).status_code == 200
    assert client.get(f"/api/session/{sid}/history", headers=bob).json()["total"] == 2
    assert client.delete(f"/api/session/{sid}", headers=bob).status_code == 403
    assert client.post(f"/api/session/{sid}/stop", headers=bob).status_code == 403
    assert client.get("/api/session", headers=bob).json()["total"] == 0
    assert AuditAction.SESSION_READ in audit_actions(db, sid)


def test_purge_expired(client, alice, db):
    keep = create(client, alice)["id"]
    old = create(client, alice, retention_days=1)["id"]
    add_events(db, keep, 2)
    add_events(db, old, 2)

    assert purge_expired(db, now=utcnow()) == 0
    assert purge_expired(db, now=utcnow() + timedelta(days=2)) == 1  # keep is 30d
    db.expire_all()
    remaining = set(db.scalars(select(EmotionEvent.session_id)).all())
    assert remaining == {uuid.UUID(keep)}
    assert AuditAction.SESSION_EXPIRED in audit_actions(db, old)
    assert client.get(f"/api/session/{old}", headers=alice).status_code == 404
