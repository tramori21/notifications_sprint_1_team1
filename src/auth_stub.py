from uuid import UUID

from fastapi import FastAPI

app = FastAPI(title="Auth Stub")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users/{user_id}")
async def get_user(user_id: UUID) -> dict[str, object]:
    short_id = str(user_id).split("-")[0]

    return {
        "id": str(user_id),
        "email": f"user-{short_id}@example.com",
        "first_name": "Алексей",
        "last_name": "Тестовый",
        "timezone": "Europe/Moscow",
        "is_notifications_enabled": True,
    }
