# Operations Runbook

## Backup & Restore

- **Nightly backup (`infra/scripts/backup.sh`):**
  ```bash
  PG_URL="$DATABASE_URL" BACKUP_DIR=/var/backups/meetmind ./infra/scripts/backup.sh
  ```
  Schedule via cron (`0 3 * * *`) and copy encrypted `.sql.gz` archives to MinIO/S3 with retention.
- **Restore (`infra/scripts/restore.sh`):**
  ```bash
  ./infra/scripts/restore.sh /var/backups/meetmind/meetmind-YYYYMMDDTHHMMSSZ.sql.gz "$TARGET_PG_URL"
  ```
- **Verified restore (Phase 4):** `pg_dump` produced a `47K` gzipped archive, restored cleanly into `meetmind_restore_test` with `ON_ERROR_STOP=1` (`SELECT count(*) FROM users;` = `4`), then dropped.

## Secret & Key Rotation

- **PII encryption keys (`ADR-0036`):** Add `v2:<new_b64_key>` to `PII_ENCRYPTION_KEYS=v1:<old>,v2:<new>`, set `PII_ACTIVE_KEY_ID=v2`, restart `backend`/`worker`. Old `v1` rows continue decrypting seamlessly while all new rows encrypt with `v2`.
- **JWT secret:** Rotate `JWT_SECRET_KEY` and restart `backend`/`worker` (invalidates existing tokens; users re-authenticate).
- **Voice internal token:** Rotate `VOICE_SERVICE_TOKEN` across `backend` and `voice` simultaneously.

## Scaling

- Increase Celery `worker` `--concurrency` for batch throughput.
- Keep `worker-ml` concurrency at `1` per container on CPU; scale replicas horizontally.
- When a single VM saturates on live Whisper CPU, migrate to Kubernetes using the upgrade path documented in `ADR-0043`.

## Incident Response & Hard Deletion

- **Data deletion request:** Owner/admin executes `DELETE /api/v1/orgs/{org_id}/meetings/{meeting_id}` (`204`), removing audio objects, DB rows, `pii_mappings`, `embeddings`, and citing `qa_messages` while preserving the content-free `audit_log` entry.
- **Token compromise / refresh reuse:** Check `audit_log` for `auth.refresh.reuse_detected`; Redis automatically revokes the full refresh family.
- **Degraded live sessions:** Monitor `meetmind_live_queue_depth` and `meetmind_caption_latency_ms` on `/metrics`; WS gateway emits `{type:"degraded"}` and widens windows automatically.

## Upgrades

1. Take a fresh `backup.sh` dump.
2. Pull new commit / image tags.
3. Run `docker compose -f docker-compose.prod.yml up -d --build` (`migrate` executes `alembic upgrade head` automatically).
4. Probe `GET /health/ready` and `GET /metrics`.
