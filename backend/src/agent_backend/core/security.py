from fastapi import Header

from agent_backend.core.config import get_settings
from agent_backend.core.errors import AppException


def extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return None
    return token


async def validate_openai_auth(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> str:
    token = x_api_key or extract_bearer_token(authorization)
    if not token:
        raise AppException(status_code=401, code=4010, message="missing api credential")

    settings = get_settings()
    if token != settings.api_key:
        raise AppException(status_code=401, code=4010, message="invalid api credential")

    return token

