from fastapi import APIRouter

from agent_backend.api.routes import executions, health, models, responses, sessions, users

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(models.router, prefix="/v1", tags=["openai-compatible"])
api_router.include_router(responses.router, prefix="/v1", tags=["openai-compatible"])
api_router.include_router(users.router, prefix="/api", tags=["users"])
api_router.include_router(sessions.router, prefix="/api", tags=["sessions"])
api_router.include_router(executions.router, prefix="/api", tags=["executions"])

