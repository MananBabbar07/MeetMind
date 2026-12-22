# Production Deployment Guide

Single-VM deployment using `docker-compose.prod.yml` and Caddy automatic TLS (see [ADR-0043](decisions/ADR-0043-single-vm-compose-caddy-deployment.md)).

## Prerequisites

- Ubuntu 22.04/24.04 VM (4+ vCPU, 8+ GB RAM for base stack; 8+ vCPU / 16+ GB RAM for `--profile ml`)
- Docker Engine + Compose plugin
- DNS `A` record pointing `MEETMIND_DOMAIN` to the VM public IP (ports `80`/`443` open)

## Setup

1. Copy `.env.prod.example` to a path **outside** the repository (e.g., `/etc/meetmind/.env.prod`, mode `600`).
2. Populate strong secrets: `POSTGRES_PASSWORD`, `JWT_SECRET_KEY` (>= 32 chars), `PII_ENCRYPTION_KEYS` (`v1:<base64 32 bytes>`), `VOICE_SERVICE_TOKEN`, `S3_*`, `SMTP_*`, and `CORS_ORIGINS`.
3. Validate configuration:
   ```bash
   PROD_ENV_FILE=/etc/meetmind/.env.prod docker compose -f docker-compose.prod.yml --env-file /etc/meetmind/.env.prod config -q
   ```
4. Launch:
   ```bash
   PROD_ENV_FILE=/etc/meetmind/.env.prod docker compose -f docker-compose.prod.yml --env-file /etc/meetmind/.env.prod up -d --build
   ```
   The one-shot `migrate` container runs `alembic upgrade head` before `backend` and `worker` start.

## Optional Profiles

- **ML (`worker-ml` + `voice`):** append `--profile ml` (requires `HF_TOKEN` for pyannote diarization).
- **Observability (`otel-collector`):** append `--profile obs` and set `OTEL_ENABLED=true`, `LANGFUSE_OTEL_ENDPOINT`, and `LANGFUSE_OTEL_AUTH`.

## CI Required Secrets (Image Publishing)

Image build & tag runs in `.github/workflows/ci.yml` without pushing unless secrets are set:
- `REGISTRY_USERNAME`
- `REGISTRY_PASSWORD`
- `REGISTRY_IMAGE_PREFIX`
