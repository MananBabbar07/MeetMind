import os
import subprocess
import sys
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
import sqlalchemy as sa
from httpx import ASGITransport, AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.cache.redis import get_redis
from app.config import Settings, get_settings
from app.db.session import get_db_session
from app.main import create_app

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://meetmind:meetmind@postgres:5432/meetmind_test",
)
TEST_REDIS_URL = os.getenv(
    "TEST_REDIS_URL",
    "redis://redis:6379/1",
)

TRUNCATE_SQL = """
TRUNCATE TABLE
    consent_records,
    qa_message_meetings,
    qa_messages,
    qa_sessions,
    llm_usage,
    human_labels,
    item_revisions,
    pii_mappings,
    meeting_status_transitions,
    pipeline_stage_runs,
    pipeline_jobs,
    embeddings,
    open_questions,
    decisions,
    action_items,
    transcript_segments,
    transcripts,
    org_policies,
    org_usage,
    org_quotas,
    audit_log,
    meeting_permissions,
    meeting_participants,
    meetings,
    org_invitations,
    memberships,
    organizations,
    users
RESTART IDENTITY CASCADE
"""


@pytest.fixture(scope="session")
def test_settings() -> Settings:
    return Settings(
        environment="test",
        email_backend="fake",
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        jwt_secret_key="test-secret-key-at-least-thirty-two-chars-long",
        access_token_expire_minutes=15,
        refresh_token_expire_days=7,
        default_org_max_meeting_minutes=600,
        default_org_max_storage_bytes=10_000_000,
        default_org_max_requests=100,
        log_level="WARNING",
    )


@pytest.fixture(scope="session", autouse=True)
def apply_migrations() -> Iterator[None]:
    backend_root = Path(__file__).resolve().parent.parent
    env = os.environ.copy()
    env["DATABASE_URL"] = TEST_DATABASE_URL
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=backend_root,
        env=env,
        check=True,
    )
    yield


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.execute(sa.text(TRUNCATE_SQL))
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.fixture
async def redis_client() -> AsyncIterator[Redis]:
    client = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    await client.flushdb()
    yield client
    await client.flushdb()
    await client.aclose()


@pytest.fixture
async def client(
    test_settings: Settings,
    db_session: AsyncSession,
    redis_client: Redis,
) -> AsyncIterator[AsyncClient]:
    app = create_app(test_settings)

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db_session

    async def override_redis() -> AsyncIterator[Redis]:
        yield redis_client

    def override_settings() -> Settings:
        return test_settings

    app.dependency_overrides[get_db_session] = override_db
    app.dependency_overrides[get_redis] = override_redis
    app.dependency_overrides[get_settings] = override_settings

    from app.api.deps import get_app_settings

    app.dependency_overrides[get_app_settings] = override_settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client


async def register_user(
    client: AsyncClient,
    email: str,
    full_name: str = "Test User",
    password: str = "StrongPassword123!",
) -> dict[str, object]:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": password},
    )
    assert response.status_code == 201, response.text
    data: dict[str, object] = response.json()
    return data


def auth_headers(auth_response: dict[str, object]) -> dict[str, str]:
    tokens = auth_response["tokens"]
    assert isinstance(tokens, dict)
    access_token = str(tokens["access_token"])
    return {"Authorization": f"Bearer {access_token}"}
