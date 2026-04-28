from typing import Any
from uuid import UUID

import httpx

from src.core.config import settings


class UserNotFoundError(Exception):
    pass


class AuthServiceTemporaryError(Exception):
    pass


async def get_user(user_id: UUID) -> dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{settings.auth_service_url}/users/{user_id}")
    except httpx.RequestError as exc:
        raise AuthServiceTemporaryError from exc

    if response.status_code == 404:
        raise UserNotFoundError

    if response.status_code >= 500:
        raise AuthServiceTemporaryError

    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise AuthServiceTemporaryError from exc

    return response.json()