# syntax=docker/dockerfile:1
# The backend image. Python is pinned to the version the engine is tested on,
# and numpy stays pinned at 1.26.4 (Rules.md §1).
FROM python:3.10.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# psycopg2-binary ships its own libpq. Everything else is a manylinux wheel, so
# the runtime image needs no compiler. The longer timeout keeps a slow mirror
# from failing the build on one large wheel.
COPY requirements.txt .
RUN pip install --no-cache-dir --timeout 120 --retries 5 -r requirements.txt

COPY . .

# The telemetry volume is mounted here. Create it with the app user's ownership
# so the first mount inherits a writable directory.
RUN useradd --create-home --uid 1000 appuser \
    && mkdir -p /app/logs \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

# Compose overrides this with the migration step and the host-networking bind
# address. Running the image alone still starts a usable server on all
# interfaces.
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
