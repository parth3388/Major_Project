# MindPulse AI

Facial-expression and vocal-signal analysis with user accounts and saved history.

- **Frontend:** React 19 + Vite, React Router, Recharts, lucide-react
- **Backend:** FastAPI, SQLAlchemy 2, Alembic migrations
- **Database:** SQLite by default (zero setup) or PostgreSQL (recommended for production). Selected by `DATABASE_URL`.
- **ML:** Keras face model + scikit-learn audio model (loaded lazily, optional for running the rest of the app)

> Predictions are estimates of visible/audible patterns, not a clinical assessment.

## Project structure

```
MindPulse-AI/
├── backend/
│   ├── main.py                  # app factory, CORS, routers, health
│   ├── core/                    # config (env), security (bcrypt/JWT), errors, rate limit, logging
│   ├── db/session.py            # engine, session, Base
│   ├── models/                  # SQLAlchemy models: User, AuthToken, Analysis
│   ├── schemas/                 # Pydantic request/response models + validation
│   ├── services/                # business logic: auth, analyses, email, model inference, fusion
│   ├── api/deps.py              # auth + CSRF dependencies
│   ├── api/routes/              # auth.py, analyses.py, predict.py (thin HTTP layer)
│   ├── ml/
│   │   ├── paths.py             # all model/dataset locations in one place
│   │   ├── models/              # emotion_model.keras, audio_emotion_model.pkl, haar cascade
│   │   ├── data/                # fer2013/, audio_dataset/, *.npy, audio_sample.wav
│   │   ├── training/            # train_model.py, train_audio_model.py, loaders, dataset checks
│   │   └── realtime/            # webcam/mic demo scripts, multimodal_engine.py
│   ├── migrations/              # Alembic (versions/0001_initial.py)
│   ├── tests/                   # pytest suite
│   └── requirements*.txt
├── frontend/src/
│   ├── api/                     # fetch client + auth/analyses API modules
│   ├── context/AuthContext.jsx  # auth state
│   ├── hooks/                   # useCamera, useAsync
│   ├── components/{ui,layout,analysis}/
│   ├── pages/                   # Dashboard, Face/Voice/Multimodal, History, Settings, auth/*
│   └── styles/global.css        # design tokens + components
├── alembic.ini
├── .env.example
└── README.md
```

## Quick start

Prerequisites: Python 3.11+, Node 20+.

```bash
# 1. Configure
cp .env.example .env            # then set SECRET_KEY (see below)

# 2. Backend
python -m venv .venv            # the old .venv in this repo points at another machine; recreate it
.venv\Scripts\activate          # Windows   (source .venv/bin/activate on macOS/Linux)
pip install -r backend/requirements.txt
alembic upgrade head            # creates the database tables
uvicorn backend.main:app --reload --port 8000

# 3. Frontend (second terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173  (proxies /api to :8000)
```

Generate a secret key: `python -c "import secrets; print(secrets.token_urlsafe(64))"`.
In development a random key is generated per process if `SECRET_KEY` is empty (sessions end on restart).

### Enabling face / voice prediction

Auth, dashboard and history work without ML libraries. Prediction endpoints answer `503 ml_unavailable` until you install them:

```bash
pip install -r backend/requirements-ml.txt
```

The model files in `backend/ml/models/` are used by default
(override with `FACE_MODEL_PATH` / `AUDIO_MODEL_PATH`).

### Training and demo scripts

Run from the project root as modules (so imports resolve):

```bash
python -m backend.ml.training.train_model          # face model  -> backend/ml/models/
python -m backend.ml.training.audio_data_loader    # build audio_X/audio_y
python -m backend.ml.training.train_audio_model    # audio model -> backend/ml/models/
python -m backend.ml.realtime.multimodal_engine    # live webcam + mic demo
```

## Environment variables

See [.env.example](.env.example). Never commit `.env`.

| Variable | Default | Notes |
|---|---|---|
| `ENVIRONMENT` | `development` | `production` enforces `SECRET_KEY` and `COOKIE_SECURE=true`, hides `/docs` |
| `SECRET_KEY` | random (dev only) | **Required in production.** Signs session tokens |
| `DATABASE_URL` | SQLite file `backend/mindpulse.db` | e.g. `postgresql://user:pass@host:5432/mindpulse` |
| `COOKIE_SECURE` | `false` | Must be `true` behind HTTPS |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Comma-separated allowed frontend origins |
| `FRONTEND_URL` | `http://localhost:5173` | Used in emailed links |
| `SMTP_HOST/PORT/USERNAME/PASSWORD`, `MAIL_FROM` | empty | Without `SMTP_HOST`, reset/verify links are **logged** by the server (dev only) |
| `AUTH_RATE_LIMIT`, `PREDICT_RATE_LIMIT` (+ `_WINDOW`) | 10/60s, 30/60s | Per client IP, in memory |
| `VITE_API_URL` (frontend/.env) | empty | Only when the API is on another origin |

## Database

Tables (see `backend/models`, `backend/migrations/versions/0001_initial.py`):

- `users` — id PK, `email` (unique, indexed, stored lowercase), `full_name`, `password_hash` (bcrypt), `role`, `is_active`, `email_verified_at`, `token_version`, timestamps.
- `auth_tokens` — single-use password-reset / email-verify tokens; only a SHA-256 hash is stored. FK → `users` (cascade).
- `analyses` — one row per saved prediction: `user_id` FK (cascade), `kind` (`face|voice|multimodal`), `prediction`, `confidence`, `scores` JSON, `details` JSON, `created_at`. Indexed on `(user_id, created_at)` and `(user_id, kind)`.

### PostgreSQL setup

```sql
CREATE USER mindpulse WITH PASSWORD 'choose-a-strong-password';
CREATE DATABASE mindpulse OWNER mindpulse;
```
```bash
# in .env
DATABASE_URL=postgresql://mindpulse:choose-a-strong-password@localhost:5432/mindpulse
alembic upgrade head
```

### Migrations

```bash
alembic upgrade head                                   # apply
alembic revision --autogenerate -m "describe change"   # after editing models
alembic downgrade -1                                   # roll back one step
```

## Authentication

1. `POST /api/auth/signup` / `signin` verify input, hash/check the password with bcrypt (cost 12) and set an **HttpOnly, SameSite=Lax** cookie containing a signed JWT (`Secure` when `COOKIE_SECURE=true`). It is a session cookie by default; "Remember me" makes it last 30 days.
2. The SPA calls `GET /api/auth/me` on load; `RequireAuth` guards private routes and sends signed-out users to `/signin` (then back to where they were going). Any `401` from the API signs the UI out.
3. Password reset: `forgot-password` always answers the same message (no account enumeration) and emails a 30-minute single-use link; `reset-password` sets the password and bumps `token_version`, which invalidates every existing session.
4. Email verification (on by default, `REQUIRE_EMAIL_VERIFICATION`): signup creates the account but does **not** sign in. A link is emailed; sign-in (and any existing session) is refused with `email_not_verified` until it is opened. `resend-verification` issues a fresh link and revokes the old one. Real delivery needs SMTP (see `.env.example`); without it the link is printed in the backend terminal.
5. CSRF: all state-changing requests must carry `X-Requested-With: MindPulse` (the frontend client adds it) in addition to SameSite cookies and a restricted CORS allow-list.
6. Brute-force protection: in-memory per-IP rate limits on auth and prediction routes. If you run several workers/instances, enforce limits at your proxy or add a shared store.

## API

Interactive docs at `http://localhost:8000/docs` (development only). All routes are under `/api`.

| Method & path | Auth | Description |
|---|---|---|
| `GET /health` | – | Liveness + DB check |
| `POST /auth/signup` · `/signin` · `/signout` | – | Create account / sign in / sign out |
| `GET /auth/me` | ✔ | Current user |
| `POST /auth/forgot-password` · `/reset-password` | – | Reset flow |
| `POST /auth/verify-email` · `/resend-verification` | – | Email verification |
| `PATCH /auth/me` · `POST /auth/change-password` | ✔ | Profile / password |
| `POST /predict/face` (`file`) | ✔ | Analyze image, saves result |
| `POST /predict/audio` (`file`) | ✔ | Analyze audio, saves result |
| `POST /predict/multimodal` (`face_file`, `audio_file`) | ✔ | Fused result, saves result |
| `GET /analyses?page=&page_size=&kind=` | ✔ | Paginated history (own records only) |
| `GET /analyses/stats` | ✔ | Dashboard totals / distribution / recent |
| `DELETE /analyses/{id}` | ✔ | Delete one of your records |

Errors always look like `{"error": {"code": "...", "message": "...", "details": ...}}` with proper status codes (401, 403, 404, 409, 422, 429, 503…).

## Tests and checks

```bash
pip install -r backend/requirements-dev.txt
pytest backend/tests            # auth, reset flow, history, isolation, rate limit, CSRF…
cd frontend && npm run lint && npm run build
```

## Deployment

Recommended (all have free tiers; nothing here is created for you):

| Part | Suggestion | Notes |
|---|---|---|
| Database | **Supabase** or Neon (managed PostgreSQL) | Use it as plain Postgres: put its connection string in `DATABASE_URL`. App auth stays in this backend, so Supabase Auth isn't needed. Migration `0002` enables deny-by-default RLS so the Supabase Data API can't expose your tables. |
| Backend | Render / Fly.io / Railway via `backend/Dockerfile` | TensorFlow needs roughly 2 GB RAM, which is usually a paid tier. Build with `--build-arg INSTALL_ML=false` for a small image without predictions. |
| Frontend | Vercel / Netlify / Cloudflare Pages | `frontend/vercel.json` proxies `/api` to your backend so cookies stay same-origin. Replace `YOUR-BACKEND-HOST`. |

Checklist:
1. Create the database and copy its connection string (Supabase: Project Settings → Database → Connection string, *use the direct or session-pooler URI*).
2. Backend env: `ENVIRONMENT=production`, `SECRET_KEY` (random 64+ chars), `DATABASE_URL`, `COOKIE_SECURE=true`, `CORS_ORIGINS` and `FRONTEND_URL` = your frontend URL, SMTP settings. The Docker image runs `alembic upgrade head` on start.
3. Deploy the frontend (`npm run build`, output `frontend/dist`) and point `/api` at the backend.
4. HTTPS is provided by those hosts; keep the API and site on the same registrable domain.

Local PostgreSQL with Docker: set `POSTGRES_PASSWORD` in `.env`, run `docker compose up -d db`, set
`DATABASE_URL=postgresql://mindpulse:<that password>@localhost:5432/mindpulse`, then `alembic upgrade head`.

Back up the database; `analyses` stores users' results.
