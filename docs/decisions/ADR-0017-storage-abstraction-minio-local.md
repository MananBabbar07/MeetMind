# ADR-0017: Object Storage Abstraction (S3/MinIO + Local Filesystem)

- **Status:** Accepted
- **Context:** Phase 2 introduces audio uploads that must be stored durably, streamed safely, validated before processing, and accessible to both the API and `worker-ml` containers without coupling business logic to one vendor.
- **Options considered:**
  - *`Storage` Protocol with S3-compatible adapter (default, MinIO in Compose) and local filesystem adapter* — Pros: local Compose mirrors production S3 semantics (presigned/streamed uploads, bucket isolation), trivially swappable to AWS S3/R2/GCS via env vars, local adapter keeps unit tests fast. Cons: adds MinIO service to Compose.
  - *Local Docker volume only* — Pros: one fewer container. Cons: harder multi-node scaling and diverges from production object storage.
  - *Direct `boto3` calls inside services* — Pros: minimal wrapper code. Cons: vendor lock-in and awkward tests.
- **Decision:** Define `Storage` Protocol in `app/storage/interface.py` with `S3Storage` (default via `STORAGE_BACKEND=s3` backed by MinIO in Compose) and `LocalStorage` (`STORAGE_BACKEND=local`). Validate file extension, magic bytes (`wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`), max upload size, and audio duration against org quotas on upload.
- **Why:** Boring, proven boundary that makes local dev match production while remaining test-friendly.
- **Consequences:** All audio reads/writes pass through `Storage`. Presigned upload URLs are supported alongside streamed multipart uploads.
- **Revisit-when:** Large concurrent uploads require direct browser-to-S3 multipart uploads with webhook completion callbacks.
