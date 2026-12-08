from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "FinSentinel API"
    APP_DEBUG: bool = False

    DATABASE_URL: str
    QDRANT_API: str
    QDRANT_URL: str
    QDRANT_COLLECTION: str = "fin_sentiment"
    GROQ_API: str | None = None
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def async_database_url(self) -> str:
        base_url = self.DATABASE_URL.split("?")[0]
        return base_url.replace("postgresql://", "postgresql+asyncpg://")


settings = Settings()
