from httpx import AsyncClient

from app.middleware import REQUEST_ID_HEADER


async def test_liveness_and_readiness(client: AsyncClient) -> None:
    live = await client.get("/health/live", headers={REQUEST_ID_HEADER: "health-req-1"})
    assert live.status_code == 200
    assert live.headers[REQUEST_ID_HEADER] == "health-req-1"
    assert live.json()["status"] == "ok"

    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.headers[REQUEST_ID_HEADER]
    assert ready.json() == {"status": "ok", "database": "ok", "redis": "ok"}
