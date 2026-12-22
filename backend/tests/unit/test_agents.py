import json

from app.agents.action_items import run_action_items_agent
from app.agents.chunking import AgentSegment, chunk_agent_segments, deduplicate_texts
from app.agents.decisions import run_decisions_agent
from app.agents.judge import run_judge
from app.agents.open_questions import run_open_questions_agent
from app.agents.reviewer import run_reviewer
from app.agents.sentiment import run_sentiment_agent
from app.agents.summarizer import run_summarizer
from app.db.models.pipeline import ReviewVerdict
from app.llm.fake import FakeLLMProvider


def _segments() -> list[AgentSegment]:
    return [
        AgentSegment(
            segment_id="s1",
            speaker_label="SPEAKER_00",
            start_ms=0,
            end_ms=4000,
            text="Great progress! We decided to launch on Friday.",
        ),
        AgentSegment(
            segment_id="s2",
            speaker_label="SPEAKER_01",
            start_ms=4000,
            end_ms=8000,
            text="I will send the release notes before Thursday.",
        ),
        AgentSegment(
            segment_id="s3",
            speaker_label="SPEAKER_00",
            start_ms=8000,
            end_ms=12000,
            text="Open question: should we enable strict judge mode?",
        ),
    ]


def test_chunking_and_deduplication() -> None:
    segs = _segments()
    chunks = chunk_agent_segments(segs, max_tokens=10, overlap_segments=1)
    assert len(chunks) >= 2
    deduped = deduplicate_texts(
        ["Send release notes Thursday", "Send release notes Thursday", "Update roadmap"],
        key_fn=lambda x: x,
    )
    assert len(deduped) == 2


async def test_all_agents_reviewer_and_judge() -> None:
    provider = FakeLLMProvider()
    segs = _segments()

    summary, sum_ver, _ = await run_summarizer(provider, segs)
    assert summary.summary
    assert sum_ver == "summarizer_v1"

    actions, act_rej, act_ver, _ = await run_action_items_agent(provider, segs, 15000)
    assert len(actions) == 1
    assert act_rej == []
    assert act_ver == "action_item_v1"

    decisions, dec_rej, _, _ = await run_decisions_agent(provider, segs, 15000)
    assert len(decisions) == 1
    assert dec_rej == []

    questions, q_rej, _, _ = await run_open_questions_agent(provider, segs, 15000)
    assert len(questions) == 1
    assert q_rej == []

    sentiment, _, _ = await run_sentiment_agent(provider, segs)
    assert sentiment.overall_label == "positive"
    assert len(sentiment.segments) == 3

    review, _, _ = await run_reviewer(
        provider,
        item_type="action_item",
        item_text=actions[0].text,
        cited_span=actions[0].source_quote,
    )
    assert review.verdict == ReviewVerdict.SUPPORTED

    judge, judge_ver, _ = await run_judge(
        provider,
        item_type="action_item",
        item_text=actions[0].text,
        cited_span=actions[0].source_quote,
    )
    assert judge.composite_score == 0.8625
    assert judge_ver == "judge_v1"


async def test_action_items_rejects_uncited_output() -> None:
    def responder(_req: object) -> str:
        return json.dumps(
            {
                "items": [
                    {
                        "text": "Hallucinated task",
                        "segment_ids": ["nonexistent"],
                        "timestamp_start_ms": 0,
                        "timestamp_end_ms": 1000,
                        "source_quote": "fake quote",
                    }
                ]
            }
        )

    provider = FakeLLMProvider(responder=responder)
    accepted, rejected, _, _ = await run_action_items_agent(provider, _segments(), 15000)
    assert accepted == []
    assert len(rejected) == 1
