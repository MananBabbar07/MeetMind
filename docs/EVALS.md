# Evaluation Harness

## Overview

`evals/` measures transcription quality (WER), extraction quality (action-item and decision precision/recall/F1), and judge agreement against human labels. It enforces quality gates in CI using `evals/thresholds.json`.

- **Default CI mode (`--mode ci`):** uses `FakeLLMProvider` and `HashEmbedder` (no network, no model downloads). Verifies harness wiring, citation validation, matching logic, and prompt/schema regressions.
- **ML mode (`--mode ml`):** uses `BAAI/bge-small-en-v1.5` (`SentenceTransformerEmbedder`) for semantic matching. Executed via optional `workflow_dispatch` CI job or locally with `worker-ml` deps.

## Running Locally

```bash
make eval
```

Or directly inside `backend`:

```bash
PYTHONPATH=/app:/ python -m evals.runner --mode ci --output /tmp/eval-report.json
```

## Metrics

1. **WER (`jiwer.wer`):** word error rate comparing `reference_transcript` against `hypothesis_transcript`. Lower is better.
2. **Action Item & Decision Precision / Recall / F1:**
   - Each predicted item is matched 1-to-1 against ground-truth items.
   - A match succeeds when **both**:
     - Cosine similarity of item text embeddings ≥ `matching.min_similarity` (default `0.45`)
     - Timestamp IoU overlap ratio ≥ `matching.min_time_overlap` (default `0.25`)
   - Higher is better.
3. **Judge Agreement & Cohen's Kappa:**
   - Binary agreement between judge verdict (`composite_score >= 0.7`) and human label (`positive`/`negative`), plus `cohens_kappa` (`null` if sample lacks variance).

## Dataset Format

Drop real labeled meetings under `evals/data/<dataset_name>/meetings.json` following this schema (`evals/dataset.py`):

```json
{
  "version": "1.0",
  "meetings": [
    {
      "id": "meeting-001",
      "title": "Example Meeting",
      "duration_ms": 60000,
      "reference_transcript": "Ground-truth spoken text...",
      "hypothesis_transcript": "ASR output text...",
      "segments": [
        {
          "segment_id": "s1",
          "speaker_label": "SPEAKER_00",
          "start_ms": 0,
          "end_ms": 5000,
          "text": "We decided to..."
        }
      ],
      "expected_action_items": [
        { "text": "...", "timestamp_start_ms": 5000, "timestamp_end_ms": 10000 }
      ],
      "expected_decisions": [
        { "text": "...", "timestamp_start_ms": 0, "timestamp_end_ms": 5000 }
      ],
      "expected_open_questions": [
        { "text": "...", "timestamp_start_ms": 10000, "timestamp_end_ms": 15000 }
      ],
      "judge_cases": [
        {
          "item_type": "action_item",
          "item_text": "...",
          "cited_span": "...",
          "human_label": "positive"
        }
      ]
    }
  ]
}
```

## Threshold Configuration (`evals/thresholds.json`)

```json
{
  "max_wer": 0.2,
  "min_action_item_f1": 0.8,
  "min_decision_f1": 0.8,
  "min_judge_agreement": 0.8,
  "matching": {
    "min_similarity": 0.45,
    "min_time_overlap": 0.25
  }
}
```

The runner exits with code `1` if any threshold is violated.


## Phase 3 Retrieval & Permission-Leakage Evals

Dataset: `evals/data/synthetic/retrieval.json` (multi-meeting, multi-org corpus with private, draft, quarantined, and adversarial permission-negative queries).

| Metric | Threshold (`evals/thresholds.json`) | CI Gate |
| --- | --- | --- |
| `recall_at_k` (`k=8`) | `>= 0.8` | Hard fail |
| `mrr` | `>= 0.75` | Hard fail |
| `citation_validity_rate` | `== 1.0` | Hard fail |
| `answer_faithfulness` | `>= 0.7` | Hard fail |
| `permission_leak_rate` | `== 0.0` | Hard fail (zero tolerance) |


## Phase 4 Live Evaluation Metrics

Implemented in `evals/live_eval.py` and gated in `evals/runner.py` / `evals/thresholds.json`.

- **Dataset note:** No real labeled meetings are currently stored under `evals/data/`; CI runs synthetic transcripts with `FakeLiveTranscriber` and states this plainly.
- `caption_latency_p95_ms <= 4000.0` (measured CI: `0.13 ms` with `FakeLiveTranscriber`)
- `live_vs_batch_wer_delta <= 0.25` (measured CI: `0.0`)
- `live_item_precision >= 0.7` (measured CI: `1.0`)
- `resume_correctness_rate == 1.0` (measured CI: `1.0`)
