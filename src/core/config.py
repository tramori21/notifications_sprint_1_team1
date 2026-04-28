from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "Notification Service"

    postgres_dsn: str = "postgresql+asyncpg://app:password@postgres:5432/notifications"
    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    rabbitmq_exchange: str = "notifications"
    rabbitmq_queue: str = "notifications.email"
    rabbitmq_routing_key: str = "email"
    rabbitmq_dlx: str = "notifications.dlx"

    auth_service_url: str = "http://auth_stub:8001"

    smtp_host: str = "mailhog"
    smtp_port: int = 1025
    email_from: str = "no-reply@movies.local"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")


settings = Settings()
