FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (psycopg2 build prerequisites are bundled in the binary wheel, but
# libpq is useful for healthchecks / debugging).
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-live.txt ./
RUN pip install -r requirements.txt
# Live FYERS WebSocket tick feed. Installed --no-deps on purpose: the SDK's declared
# deps would shadow stdlib asyncio, downgrade aiohttp, and add 50MB+ of unused AWS
# packages. requirements-live.txt lists only what its websocket module imports.
RUN pip install --no-deps -r requirements-live.txt

COPY . .

RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
