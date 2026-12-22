# ADR-0033: Dedicated Internal Voice Service (STT + Piper TTS)

- **Status:** Accepted
- **Context:** Voice Q&A requires short-utterance speech-to-text (`faster-whisper` small) and text-to-speech (`Piper`), which carry heavyweight binaries/models that do not belong in the lean FastAPI image.
- **Options considered:**
  - *Separate internal `voice` service (own Docker target, Compose profile `ml`, shared `X-Internal-Token`) behind `VoiceClient` Protocol + `FakeVoiceClient` for tests/CI* — Pros: keeps API image small, clean failure isolation, supports `delivery=text` (used by Phase 4 live mode) and `delivery=speech`, avoids storing question audio by default, caches TTS output briefly in Storage. Cons: extra Compose service under `ml` profile.
  - *Bundle Piper and faster-whisper inside backend container* — Pros: one fewer container. Cons: bloats API memory and deploys.
- **Decision:** Add `voice/` service exposing `/health`, `/stt`, and `/tts` protected by `VOICE_SERVICE_TOKEN`. Backend accesses it solely via `VoiceClient` (`HttpVoiceClient` / `FakeVoiceClient`). Question audio is processed in memory and not stored. TTS responses are cached briefly under `tts_cache/{hash}.wav`. Track Q&A requests and `voice_seconds` against org quotas.
- **Why:** Clean separation of concerns, zero egress of spoken questions, and first-class `text` delivery path ready for Phase 4.
- **Consequences:** `make up-ml` starts both `worker-ml` and `voice`; default `make up` and CI use `FakeVoiceClient`.
- **Revisit-when:** Latency demands streaming bidirectional audio synthesis.
