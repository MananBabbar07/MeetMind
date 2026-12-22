# ADR-0043: Single-VM Docker Compose + Caddy Deployment (No Kubernetes)

## Status
Accepted

## Context
MeetMind runs PostgreSQL + `pgvector`, Redis, MinIO, FastAPI backend, Celery worker, Next.js web app, and optional ML/observability profiles. At portfolio/beta scale (<= 10 concurrent live sessions), managing Kubernetes adds significant operational overhead without proportional benefit.

## Options Considered
1. **Kubernetes (EKS/GKE/k3s)**
   - Pros: Auto-scaling, rolling upgrades, declarative HPA.
   - Cons: High idle cost, ingress/cert-manager/CSI complexity, overkill for single-VM targets.
2. **Single VM with Docker Compose (`docker-compose.prod.yml`) + Caddy**
   - Pros: Automatic Let's Encrypt TLS, simple reverse proxy routing (`/api/v1/*`, `/health/*`, `/metrics` -> `backend`, everything else -> `web`), env secrets outside repo, resource limits, restart policies, migrate-on-deploy job, nightly `pg_dump` backup.
   - Cons: Single host ceiling and brief restart window during deploys.

## Decision
Use `docker-compose.prod.yml` with `infra/caddy/Caddyfile`, `.env.prod.example` (real `.env.prod` stored outside repo), one-shot `migrate` service, memory limits, and `infra/scripts/{backup,restore}.sh`.

## Why
Boring, proven, low-cost deployment operable by one engineer with zero cluster tax.

## Consequences
- Backups tested via `pg_dump | gzip` -> restore into clean DB (`4` seeded users verified).
- ML (`worker-ml`, `voice`) and observability (`otel-collector`) stay opt-in via Compose profiles.

## Revisit When / Upgrade Path to Kubernetes
When sustained load exceeds one VM (> 10 concurrent live CPU sessions or HA SLA required):
1. Move PostgreSQL to managed RDS/Cloud SQL (`pgvector`), Redis to managed ElastiCache/Memorystore, and audio to S3/GCS.
2. Deploy stateless `backend`, `web`, `worker`, and `voice` containers to Kubernetes with Deployments, HPAs (CPU + queue depth), and a `Job` for `alembic upgrade head`.
3. Terminate TLS via Ingress/Gateway API and externalize secrets via External Secrets Operator / KMS implementing `KeyProvider`.
