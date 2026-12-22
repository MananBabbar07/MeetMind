# ADR-0020: Speaker Diarization and Word Alignment

- **Status:** Accepted
- **Context:** Multi-speaker transcripts need speaker attribution for accurate action-item ownership and meeting readability, yet `pyannote.audio` requires a gated Hugging Face token (`HF_TOKEN`) that may be absent in local or CI environments.
- **Options considered:**
  - *`pyannote.audio` 3.1 behind a `Diarizer` Protocol with graceful fallback to `"Speaker"`* — Pros: state-of-the-art open-source diarization when `HF_TOKEN` is set; never breaks local/CI runs when missing or failing; records `transcript.diarization_status`. Cons: fallback collapses speakers into a single label.
  - *Hard-fail jobs when `HF_TOKEN` is missing* — Pros: forces diarization setup. Cons: breaks local Compose out of the box.
  - *Hosted diarization API* — Pros: no HF token. Cons: sends raw audio externally and violates local-first constraint.
- **Decision:** Run `pyannote.audio` 3.1 via `Diarizer` Protocol. On missing `HF_TOKEN` or runtime error, fall back to `"Speaker"`, record `diarization_status` (`completed` / `skipped_no_token` / `failed_fallback`), and align turns to Whisper words by maximum time overlap. Merge consecutive words by speaker into ordered `transcript_segments`.
- **Why:** Preserves pipeline reliability across constrained local environments while maximizing attribution quality when configured.
- **Consequences:** Alignment logic is pure Python and exhaustively unit-tested independent of PyTorch.
- **Revisit-when:** Acoustic diarization quality struggles on overlapping speech or GPU availability enables newer diarization models.
