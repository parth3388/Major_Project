# MindPulse AI — Emotion Recognition & Mental Health Monitoring

A multimodal web application that estimates emotions from webcam frames and
microphone audio, fuses them with confidence-weighted late fusion, and shows
live estimates plus historical mood trends. Team 33, GLA University.

> **MindPulse AI only produces estimates from face and voice cues. It does not
> diagnose any condition and is not a substitute for a professional.**

## Status

| Phase | Scope | State |
|-------|-------|-------|
| 1 | Foundation (FastAPI + React skeleton, health check) | Done |
| 2 | Database, auth, sessions, consent, audit log | **Done (backend only)** |
| 3 | Visual emotion recognition | **Baseline integrated (not yet evaluated)** |
| 4 | Audio emotion recognition | Planned |
| 5 | Multimodal fusion | Planned |
| 6 | Live dashboard UI (login, consent screen, capture) | Planned |
| 7 | History charts, retention, deletion UI | Planned |
| 8 | Integration and evaluation | Planned |
| 9 | Final delivery | Planned |

A pretrained visual baseline (FER+ ONNX model) is integrated behind
`POST /api/emotion/predict`. **Its accuracy has not been measured** (the
evaluation dataset has not been supplied yet). There is no audio model or
fusion yet, and the frontend does not yet use the auth/session/prediction APIs.

## Project layout

```
backend/
  app/main.py         app factory, CORS, router wiring
  app/config.py       settings from MINDPULSE_* env vars (+ secret validation)
  app/db.py           engine / session wiring (no auto table creation)
  app/models.py       User, AnalysisSession, EmotionEvent, AuditLog
  app/enums.py        roles, consent/session states, labels, audit actions
  app/schemas.py      Pydantic request/response models
  app/security.py     Argon2 password hashing, JWT helpers
  app/deps.py         get_current_user / require_role dependencies
  app/services/       session lifecycle rules, audit writer
  app/api/            routers: health, auth, sessions
  app/cli.py          operational commands (purge-expired, set-role)
  app/ml/visual/      detector, preprocessing, ONNX model, estimator, evaluation
  models/manifest.json  verified model provenance (weights are gitignored)
  alembic/            migrations
  tests/              pytest suite
frontend/             React + Vite + Chart.js
docs/                 architecture and evaluation notes (later phases)
```

## Prerequisites

- Python 3.11+
- Node.js 20+ and npm

## Setup

```powershell
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -r requirements-ml.txt   # onnxruntime, opencv-headless, numpy (CPU)
copy ..\.env.example .env         # then edit; .env is gitignored

# Create / upgrade the database schema (never done automatically)
alembic upgrade head

# Frontend
cd ..\frontend
npm install
```

`MINDPULSE_SECRET_KEY` signs access tokens. If unset outside production, a
random per-process key is generated (tokens stop working on restart). In
`production` the app refuses to start without a key of at least 32 characters:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Run

```powershell
# Terminal 1 - backend on http://127.0.0.1:8000
cd backend; .venv\Scripts\activate
uvicorn app.main:app --reload

# Terminal 2 - frontend on http://localhost:5173
cd frontend; npm run dev
```

- Interactive API docs (try endpoints, "Authorize" with the login token): http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/health

## Test

```powershell
cd backend;  .venv\Scripts\python -m pytest     # uses temp SQLite DBs + test secrets
cd frontend; npm test; npm run build
```

## Database & migrations

SQLAlchemy 2.x models; Alembic migrations in `backend/alembic/versions`.
URL comes from `MINDPULSE_DATABASE_URL` (default `sqlite:///./mindpulse.db`).
Column types are portable, so PostgreSQL works by changing the URL and
installing a driver (e.g. `psycopg`); only SQLite is tested so far.

```powershell
alembic upgrade head                              # apply migrations
alembic downgrade -1                              # roll back one step
alembic revision --autogenerate -m "describe"     # after changing models.py (review the output!)
```

Tables: `users`, `sessions`, `emotion_events`, `audit_logs`. All timestamps are
UTC-aware. Foreign keys are declared with `ON DELETE CASCADE` (user → sessions
→ events) and `SET NULL` for audit rows; the session → events cascade is tested.
There is no user-deletion API yet.

## Authentication & authorization

- Registration (`user` role only) and login with email + password (min 10 chars).
  Passwords are hashed with Argon2id; plaintext is never stored or logged.
- Login returns a signed JWT (HS256) valid for `ACCESS_TOKEN_EXPIRE_MINUTES`;
  clients send `Authorization: Bearer <token>`.
- Authorization is enforced server-side on every session route:
  - Owner: full control of their sessions.
  - `admin`: may *read* any session and its history (audited as `session.read`);
    cannot start/stop/consent/delete other users' sessions.
  - Anyone else: `403`, recorded as `access.denied`.
- Promote an admin out-of-band: `python -m app.cli set-role someone@example.com admin`.

**Token limitations:** stateless JWT, no refresh tokens and no server-side
revocation/logout (a token stays valid until it expires); no login rate
limiting or account lockout; no email verification or password reset. These are
known gaps for a later hardening pass.

## API (all under `/api`)

| Method | Path | Auth | Purpose | Codes |
|--------|------|------|---------|-------|
| GET | `/health` | no | liveness | 200 |
| POST | `/auth/register` | no | create account | 201, 409, 422 |
| POST | `/auth/login` | no | get access token | 200, 401, 422 |
| GET | `/auth/me` | yes | current user | 200, 401 |
| POST | `/session` | yes | create session (`consent=pending`); optional `{"retention_days": n}` | 201, 401, 422 |
| GET | `/session?limit&offset&status` | yes | own sessions, newest first | 200, 401, 422 |
| GET | `/session/{id}` | yes | session details | 200, 401, 403, 404 |
| PUT | `/session/{id}/consent` | owner | `{"status": "granted"\|"withdrawn"}` | 200, 401, 403, 404, 409 |
| POST | `/session/{id}/start` | owner | start; **403 unless consent granted** | 200, 401, 403, 404, 409 |
| POST | `/session/{id}/stop` | owner | stop (idempotent) | 200, 401, 403, 404 |
| GET | `/session/{id}/history?from&to&limit&offset` | owner/admin | stored derived events | 200, 401, 403, 404, 422 |
| DELETE | `/session/{id}` | owner | erase derived events | 200, 401, 403, 404 |

`/emotion/predict` from the synopsis is intentionally not implemented yet
(Phases 3-5); no API in this phase can create emotion events.

### Session lifecycle

```
created --consent granted--> created --start--> active --stop--> stopped
   |                                      |
   +---- consent withdrawn ---------------+--> stopped (ends session)
any state --DELETE--> deleted (events erased, metadata tombstone kept)
```

- Starting requires `consent_status = granted`; a stopped session never
  restarts and consent cannot be re-granted after withdrawal (create a new session).
- **Deletion policy:** all `emotion_events` of the session are hard-deleted; the
  `sessions` row stays as a metadata tombstone (`status=deleted`, hidden from
  every API, 404) so audit entries keep a valid reference.
- **Retention:** every session gets `retention_until` (default 30 days, max 365).
  `python -m app.cli purge-expired` erases events of sessions past that date
  (tested). **There is no automatic scheduler yet**; run the command from cron /
  Task Scheduler until one is added.

### Audit log

Actions recorded (ids + action + UTC time only): `user.register`, `user.login`,
`user.login_failed`, `session.create`, `consent.granted`, `consent.withdrawn`,
`session.start`, `session.start_denied`, `session.stop`, `session.read`,
`session.history_view`, `session.delete`, `session.expired_delete`,
`access.denied`. No passwords, tokens, emails of failed logins, or media.
There is no API to read the audit log yet (inspect via the database).

## Visual model weights

Weights are not committed (`backend/models/weights/` is gitignored). Download
the official file and verify it against the manifest:

```powershell
cd backend
curl -L -o models\weights\emotion-ferplus-8.onnx https://github.com/onnx/models/raw/main/validated/vision/body_analysis/emotion_ferplus/model/emotion-ferplus-8.onnx
.venv\Scripts\python -m app.ml.visual.model     # prints OK or FAILED
```

Without weights the API still runs; predictions return `503` and weight-dependent
tests are skipped. Details, probability semantics and limitations:
[docs/visual-model.md](docs/visual-model.md).

### `POST /api/emotion/predict?session_id=<uuid>`

Body: one raw JPEG/PNG frame (`Content-Type: image/jpeg` or `image/png`, max
`MINDPULSE_VISUAL_MAX_FRAME_BYTES`). On **every** request the server checks:
token -> session exists -> caller owns it (admins are refused) -> consent
`granted` -> status `active`; consent/status are re-checked against the database
immediately before the event is stored. The frame is decoded in memory and
discarded. Responses: `200` (label or explicit `uncertain` + reason), `401`,
`403` (not owner / no consent), `404`, `409` (not active), `413`, `415`, `422`
(invalid image), `503` (model unavailable). One derived event (timestamp,
modality, label, confidence) is stored per request; probability vectors are
returned but never persisted. Consent-denied attempts are audited as
`prediction.denied`; 409s are not (to avoid flooding the log).

## Privacy principles

Raw audio/video is processed transiently and never stored by default; only
derived emotion events and timestamps are kept. Capture requires consent, which
can be withdrawn at any time and ends the session.
