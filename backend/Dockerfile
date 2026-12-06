# Backend image. Build from the project root:  docker build -f backend/Dockerfile -t mindpulse-api .
# Set INSTALL_ML=false for a small image without TensorFlow (prediction endpoints then return 503).
FROM python:3.11-slim
ARG INSTALL_ML=true
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements-ml.txt backend/
RUN if [ "$INSTALL_ML" = "true" ]; then pip install --no-cache-dir -r backend/requirements-ml.txt; \
    else pip install --no-cache-dir -r backend/requirements.txt; fi

COPY alembic.ini .
COPY backend backend
# Training data is not needed at runtime
RUN rm -rf backend/ml/data backend/tests

RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8000
# Migrations run on start so a fresh database is always brought up to date.
CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
