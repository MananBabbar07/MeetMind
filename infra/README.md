# Infrastructure

Local infrastructure assets for MeetMind.

- `postgres/init.sql`: enables `vector` (`pgvector`) and `pgcrypto` extensions and creates the isolated `meetmind_test` database used by integration tests.

Phase 4 will add production deployment manifests, reverse proxy configuration, and OpenTelemetry collector configs.
