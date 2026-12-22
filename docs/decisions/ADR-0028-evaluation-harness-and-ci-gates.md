# ADR-0028: Evaluation Harness and CI Quality Gates

- **Status:** Accepted
- **Context:** No real labeled meeting audio is supplied yet, yet extraction quality, WER, and judge agreement must be measurable automatically before Phase 3/4 and enforced in CI without downloading multi-GB ML models on every commit.
- **Options considered:**
  - *Self-contained `evals/` harness + synthetic labeled dataset + `evals/thresholds.json` + `FakeLLMProvider` default CI gate + optional ML CI job* — Pros: fast deterministic CI gate today, identical JSONL/JSON dataset format ready for real meetings dropped into `evals/data/`, computes WER (`jiwer`), precision/recall/F1 via embedding similarity + timestamp overlap, and judge agreement. Cons: synthetic CI subset validates harness integrity rather than real-world Whisper accuracy until real data arrives.
  - *Skip evals until Phase 4* — Pros: less Phase 2 work. Cons: risks silent regressions across prompts, schemas, and matching logic.
- **Decision:** Build `evals/runner.py`, `evals/metrics.py`, `evals/dataset.py`, `evals/thresholds.json`, and `evals/data/synthetic/`. Expose `make eval` outputting JSON reports. Run the deterministic `FakeLLMProvider` subset in default CI and add a manual/optional `eval-ml` CI job for real models.
- **Why:** Establishes repeatable measurement early without bloating default CI runtimes.
- **Consequences:** Matching uses combined cosine similarity (`HashEmbedder` in CI, `BAAI/bge-small-en-v1.5` when ML enabled) and timestamp IoU/overlap thresholds documented in `docs/EVALS.md`.
- **Revisit-when:** Real labeled recordings populate `evals/data/` (raise thresholds and schedule nightly ML eval runs).
