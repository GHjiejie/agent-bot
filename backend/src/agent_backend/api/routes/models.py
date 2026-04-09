from fastapi import APIRouter, Depends

from agent_backend.api.deps import openai_auth
from agent_backend.services.response_service import ResponseService


router = APIRouter()


@router.get("/models")
async def list_models(_: str = openai_auth):
    return ResponseService().list_models().model_dump(mode="json")
