from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from agent_backend.api.deps import openai_auth
from agent_backend.db.session import get_db_session
from agent_backend.schemas.responses import ResponseCreateRequest
from agent_backend.services.response_service import ResponseService


router = APIRouter()


@router.post("/responses")
async def create_response(
    payload: ResponseCreateRequest,
    db: AsyncSession = Depends(get_db_session),
    _: str = openai_auth,
):
    service = ResponseService()
    response, simulation = await service.create_response(db, payload)
    if not payload.stream:
        return response.model_dump(mode="json")

    return StreamingResponse(
        service.stream_response_events(response, simulation.final_answer),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
