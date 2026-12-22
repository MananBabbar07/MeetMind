import asyncio
import io
import json
import struct
import wave

from httpx import ASGITransport, AsyncClient

from app.config import get_settings
from app.main import create_app


def make_fixture_wav(duration_seconds: int = 2, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<h", 0) * (sample_rate * duration_seconds))
    return buf.getvalue()


async def run_demo() -> None:
    settings = get_settings()
    app = create_app(settings)
    wav_bytes = make_fixture_wav(duration_seconds=3)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://demo") as client:
        login = await client.post(
            "/api/v1/auth/login",
            json={
                "email": "owner@meetmind.example.com",
                "password": settings.seed_default_password,
            },
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['tokens']['access_token']}"}

        orgs = await client.get("/api/v1/orgs", headers=headers)
        orgs.raise_for_status()
        org_id = orgs.json()[0]["id"]

        created = await client.post(
            f"/api/v1/orgs/{org_id}/meetings",
            headers=headers,
            json={"title": "Phase 2 Demo Meeting", "consent_recorded": True},
        )
        created.raise_for_status()
        meeting_id = created.json()["id"]

        uploaded = await client.post(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/upload?sync=true",
            headers=headers,
            files={"file": ("demo.wav", wav_bytes, "audio/wav")},
        )
        uploaded.raise_for_status()

        status_resp = await client.get(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/status",
            headers=headers,
        )
        status_resp.raise_for_status()

        items_resp = await client.get(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/items",
            headers=headers,
        )
        items_resp.raise_for_status()

        bulk = await client.post(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/items/bulk-approve",
            headers=headers,
            json={},
        )
        bulk.raise_for_status()

        finalized = await client.post(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/finalize",
            headers=headers,
        )
        finalized.raise_for_status()

        emb = await client.get(
            f"/api/v1/orgs/{org_id}/meetings/{meeting_id}/embeddings",
            headers=headers,
        )
        emb.raise_for_status()

        qa_resp = await client.post(
            f"/api/v1/orgs/{org_id}/qa/ask",
            headers=headers,
            json={"question": "What did we decide about the pipeline?", "delivery": "text"},
        )
        qa_resp.raise_for_status()

        print(
            json.dumps(
                {
                    "meeting_id": meeting_id,
                    "upload_status": uploaded.json()["status"],
                    "stages": [s["stage"] for s in status_resp.json()["stages"]],
                    "llm_calls": status_resp.json()["llm_usage"]["total_calls"],
                    "action_items": len(items_resp.json()["action_items"]),
                    "decisions": len(items_resp.json()["decisions"]),
                    "open_questions": len(items_resp.json()["open_questions"]),
                    "approved_count": bulk.json()["approved_count"],
                    "final_status": finalized.json()["status"],
                    "embeddings_stored": len(emb.json()),
                    "qa_answer": qa_resp.json()["answer"],
                    "qa_citations": qa_resp.json()["citations"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(run_demo())
