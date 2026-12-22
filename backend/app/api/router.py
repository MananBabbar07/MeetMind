from fastapi import APIRouter

from app.api.routes import audit, auth, meetings, orgs, policies, quotas

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(orgs.router)
api_v1_router.include_router(meetings.router)
api_v1_router.include_router(audit.router)
api_v1_router.include_router(quotas.router)
api_v1_router.include_router(policies.router)
