from typing import Any
from uuid import UUID

import httpx

from src.core.config import settings


async def get_user(user_id: UUID) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(f"{settings.auth_service_url}/users/{user_id}")
        response.raise_for_status()
        return response.json()
