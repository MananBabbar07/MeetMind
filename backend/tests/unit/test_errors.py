from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.errors import AppError, register_exception_handlers
from app.middleware import REQUEST_ID_HEADER, RequestContextMiddleware


class _SamplePayload(BaseModel):
    count: int


async def test_consistent_error_envelope_and_request_id() -> None:
    app = FastAPI()
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    @app.get("/app-error")
    async def raise_app_error() -> None:
        raise AppError(code="CUSTOM_FAIL", message="boom", status_code=418, details={"x": 1})

    @app.post("/validate")
    async def validate_body(body: _SamplePayload) -> dict[str, int]:
        return {"count": body.count}

    @app.get("/explode")
    async def explode() -> None:
        raise RuntimeError("unexpected")

    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/app-error", headers={REQUEST_ID_HEADER: "req-123"})
        assert resp.status_code == 418
        assert resp.headers[REQUEST_ID_HEADER] == "req-123"
        assert resp.json()["error"] == {
            "code": "CUSTOM_FAIL",
            "message": "boom",
            "request_id": "req-123",
            "details": {"x": 1},
        }

        val_resp = await client.post("/validate", json={"count": "bad"})
        assert val_resp.status_code == 422
        assert val_resp.json()["error"]["code"] == "VALIDATION_ERROR"
        assert val_resp.headers[REQUEST_ID_HEADER]

        not_found = await client.get("/missing")
        assert not_found.status_code == 404
        assert not_found.json()["error"]["code"] == "HTTP_404"

        err_resp = await client.get("/explode")
        assert err_resp.status_code == 500
        assert err_resp.json()["error"]["code"] == "INTERNAL_SERVER_ERROR"
