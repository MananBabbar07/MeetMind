# Load Test Report

## Host & Environment

- **Docker Engine Linux VM:** `20` logical CPUs, `7.613 GiB` RAM allocated to Docker Desktop (Windows host)
- **Active stack:** `postgres` (`pgvector:pg16`), `redis` (`7-alpine`), `minio`, `backend` (FastAPI/uvicorn), `worker` (Celery), `web` (Next.js `15.5.31`)
- **Live ASR backend:** `LIVE_TRANSCRIBER_BACKEND=fake` (`FakeLiveTranscriber`)
- **Note on k6:** `loadtest/live_k6.js` implements the full k6 WebSocket + Q&A scenario (`make loadtest`). Because `k6` is not installed on this local host, the measurement below used an async Python `websockets` driver running `10` concurrent live sessions directly against `ws://127.0.0.1:8000/api/v1/live/ws`.

## Measured Results (`10` Concurrent Live Sessions)

| Metric | Measured Value | Target |
| --- | --- | --- |
| Concurrent sessions | `10` | `10` |
| Total run wall time | `2.37 s` | — |
| Captions emitted | `20` | — |
| Error count / rate | `0` (`0.0%`) | `0%` |
| Caption latency p50 | `95.54 ms` | — |
| Caption latency p95 | `1081.74 ms` | `<= 4000 ms` |
| Caption latency p99 | `1081.74 ms` | `<= 4000 ms` |

## Container Resource Snapshot (`docker stats --no-stream`)

| Container | CPU % | Memory |
| --- | --- | --- |
| `meetmind-backend-1` | `47.06%` | `375.6 MiB / 7.613 GiB` |
| `meetmind-worker-1` | `0.12%` | `153.3 MiB / 7.613 GiB` |
| `meetmind-minio-1` | `0.00%` | `126.7 MiB / 7.613 GiB` |
| `meetmind-postgres-1` | `7.33%` | `120.0 MiB / 7.613 GiB` |
| `meetmind-web-1` | `0.00%` | `60.08 MiB / 7.613 GiB` |
| `meetmind-redis-1` | `0.56%` | `9.66 MiB / 7.613 GiB` |

## Observations & Honest Limits

- Under `FakeLiveTranscriber`, the FastAPI WebSocket gateway, Redis state store, consent persistence, and PostgreSQL `live_draft` writes easily handle 10 concurrent sessions with `0` errors and `p95 = 1081.74 ms` (well under the `4000 ms` target).
- Real CPU saturation with `faster-whisper` (`base` int8) inside the `voice` container was **not** benchmarked on this host; run `k6 run loadtest/live_k6.js` with `--profile ml` on the target production VM to determine real Whisper CPU saturation before scaling past 10 sessions.
- **Tuning applied during testing:** added per-session `asyncio.Lock` around `AsyncSession` in `app/live/gateway.py` to eliminate concurrent SQLAlchemy operations between the caption worker and live Q&A handlers.
