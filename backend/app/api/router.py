from fastapi import APIRouter

from app.api.routes import audit, auth, live, meetings, orgs, pipeline, policies, qa, quotas

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(orgs.router)
api_v1_router.include_router(meetings.router)
api_v1_router.include_router(pipeline.router)
api_v1_router.include_router(qa.router)
api_v1_router.include_router(audit.router)
api_v1_router.include_router(quotas.router)
api_v1_router.include_router(policies.router)
api_v1_router.include_router(live.router)
