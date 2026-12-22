# ADR-0018: Audio Normalization with ffmpeg

- **Status:** Accepted
- **Context:** Users upload varied formats (`wav`, `mp3`, `m4a`, `ogg`, `webm`, `mp4`), sample rates, and stereo/multi-channel layouts; `faster-whisper` and `pyannote.audio` expect consistent 16 kHz mono PCM WAV input.
- **Options considered:**
  - *Normalize with `ffmpeg` to 16 kHz mono 16-bit PCM WAV while retaining the original object* — Pros: deterministic STT/diarization input, reliable duration inspection via `ffprobe`, original preserved for audit/re-processing. Cons: temporary extra storage and small CPU cost during normalization.
  - *Feed raw uploads straight to STT* — Pros: skips a stage. Cons: container/codec edge failures and inconsistent diarization timestamps.
  - *Overwrite the original upload* — Pros: saves storage. Cons: destroys original fidelity if resampling parameters change.
- **Decision:** Store original audio at `meetings/{org_id}/{meeting_id}/original.{ext}` and produce `normalized.wav` (16 kHz mono PCM) via `ffmpeg` (`ffprobe` extracts authoritative duration), storing both keys on the meeting record.
- **Why:** Eliminates codec surprises and enables safe re-transcription in later phases without re-uploading.
- **Consequences:** `worker-ml` (and `backend` if validating duration synchronously) requires `ffmpeg` installed. Retention cleanup must delete both original and normalized keys.
- **Revisit-when:** Storage cost warrants compressing archived normalized audio or deleting normalized WAV after finalization.
