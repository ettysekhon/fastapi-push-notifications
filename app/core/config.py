from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./push_notifications.db"
    api_key: str = "change-me-to-a-real-api-key"
    delivery_provider: str = "expo"
    receipt_poll_interval: int = 300
    api_prefix: str = "/api/v1"
    project_name: str = "Push Notification Service"


settings = Settings()
