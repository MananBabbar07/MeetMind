# ADR-0019: Batch STT with faster-whisper

- **Status:** Accepted
- **Context:** Post-meeting transcription needs accurate word-level timestamps, VAD filtering, language auto-detection, and reasonable CPU execution locally.
- **Options considered:**
  - *`faster-whisper` (`small`, `int8`, CPU default, configurable via env)* — Pros: CTranslate2 is 2-4x faster than reference Whisper on CPU, built-in Silero VAD filter and word timestamps, simple offline execution. Cons: slightly lower accuracy than `large-v3` on noisy accents.
  - *OpenAI Whisper API* — Pros: minimal local CPU. Cons: sends raw unredacted audio externally, incurs per-minute cost, violates offline local-first goal.
  - *Reference `openai-whisper` PyTorch* — Pros: direct upstream. Cons: significantly slower and higher memory on CPU.
- **Decision:** Wrap transcription behind a `Transcriber` Protocol in `app/pipeline/transcribe.py` with a `FasterWhisperTranscriber` adapter configured by `WHISPER_MODEL=small`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`, `word_timestamps=True`, `vad_filter=True`, and automatic language detection persisted on `transcripts.language`.
- **Why:** Best accuracy/speed tradeoff on CPU with zero external data egress and clean test stubbing via the Protocol.
- **Consequences:** GPU deployments can switch `WHISPER_DEVICE=cuda` and `WHISPER_MODEL=large-v3` purely via env config.
- **Revisit-when:** WER evals on real meetings exceed target thresholds on CPU `small` (bump default to `medium` or `distil-large-v3`).
