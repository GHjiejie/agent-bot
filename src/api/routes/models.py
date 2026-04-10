from fastapi import APIRouter, Depends

from api.deps import openai_auth
from services.response_service import ResponseService


router = APIRouter()


@router.get("/models")
async def list_models(_: str = openai_auth):
    return ResponseService().list_models().model_dump(mode="json")
